import cvxpy as cp
import numpy as np


class PortfolioOptimizer:
    """
    Portfolio-level allocation optimizer for bonds and equities.

    Features:
    - Total portfolio inferred from account sizes
    - Bond / equity sleeve enforced within ± tolerance
    - Bond-type composition targeted at portfolio level
    - Tax penalty only on taxable brokerage bonds except VTES
    - Minimum dollar liquidity buffer in brokerage
    - Minimum equity % in non-brokerage accounts
    - Strictly positive allocations
    """

    def __init__(
        self,
        target_bond_pct,
        accounts,
        target_bond_types,
        tax_rate,
        min_allocation=1e-3,
        tolerance=0.05,
        brokerage_min_non_equity=0.0,
        min_equity_pct_non_brokerage=0.0,
    ):
        """
        Parameters
        ----------
        target_bond_pct : float
            Target bond % of total portfolio (0–1)
        accounts : dict
            {
              'account': {
                  'amount': float,
                  'allowed_bonds': [...],
                  'allowed_equities': [...]
              }
            }
        target_bond_types : dict
            {bond_ticker: fraction_of_bond_sleeve}
        tax_rate : float
            Marginal tax rate applied to taxable brokerage bonds (except VTES)
        min_allocation : float
            Minimum allocation per variable (enforces positivity)
        tolerance : float
            Sleeve tolerance (± percentage)
        brokerage_min_non_equity : float
            Minimum dollar amount of non-equity assets in brokerage
        min_equity_pct_non_brokerage : float
            Minimum equity % for each non-brokerage account
        """

        self.accounts = accounts
        self.bond_types = list(target_bond_types.keys())
        self.target_bond_types = target_bond_types
        self.tax_rate = tax_rate
        self.min_allocation = min_allocation
        self.tolerance = tolerance
        self.brokerage_min_non_equity = brokerage_min_non_equity
        self.min_equity_pct_non_brokerage = min_equity_pct_non_brokerage
        self.equity_type = "EQUITY"

        # Portfolio totals
        self.total_portfolio = sum(acc["amount"] for acc in accounts.values())
        self.total_bond_value = target_bond_pct * self.total_portfolio
        self.total_equity_value = self.total_portfolio - self.total_bond_value

        # Flatten decision variables
        self.variables = []
        idx = 0
        for acc_name, acc in accounts.items():
            for b in self.bond_types:
                if b in acc["allowed_bonds"]:
                    self.variables.append((acc_name, b))
                    idx += 1
            for eq in acc["allowed_equities"]:
                self.variables.append((acc_name, eq))
                idx += 1

        self.n_vars = len(self.variables)

    def optimize(self):
        x = cp.Variable(self.n_vars, nonneg=True)

        # ----- Bond totals by type -----
        bond_totals = []
        for b in self.bond_types:
            idxs = [i for i, (_, t) in enumerate(self.variables) if t == b]
            bond_totals.append(
                cp.sum(cp.hstack([x[i] for i in idxs])) if idxs else 0.0
            )
        bond_totals = cp.hstack(bond_totals)

        target_values = np.array(
            [self.target_bond_types[b] * self.total_bond_value for b in self.bond_types]
        )

        deviation = bond_totals - target_values

        # ----- Tax penalty (only brokerage bonds except VTES) -----
        tax_weights = np.array(
            [
                self.tax_rate
                if (acc == "Brokerage" and t != "VTES" and t != self.equity_type)
                else 0.0
                for (acc, t) in self.variables
            ]
        )
        tax_penalty = tax_weights @ x

        objective = cp.Minimize(cp.sum_squares(deviation) + 1e-3 * tax_penalty)

        constraints = []

        # ----- Portfolio-level sleeve constraints -----
        constraints += [
            bond_totals.sum()
            >= (1 - self.tolerance) * self.total_bond_value,
            bond_totals.sum()
            <= (1 + self.tolerance) * self.total_bond_value,
        ]

        equity_idxs = [i for i, (_, t) in enumerate(self.variables) if t == self.equity_type]
        if equity_idxs:
            total_equity_expr = cp.sum(cp.hstack([x[i] for i in equity_idxs]))
            constraints += [
                total_equity_expr
                >= (1 - self.tolerance) * self.total_equity_value,
                total_equity_expr
                <= (1 + self.tolerance) * self.total_equity_value,
            ]

        # ----- Account capacity constraints -----
        for acc_name, acc in self.accounts.items():
            idxs = [i for i, (a, _) in enumerate(self.variables) if a == acc_name]
            if idxs:
                constraints.append(
                    cp.sum(cp.hstack([x[i] for i in idxs])) <= acc["amount"]
                )

        # ----- Brokerage liquidity constraint (non-equity $ minimum) -----
        if self.brokerage_min_non_equity > 0:
            idxs = [
                i
                for i, (acc, t) in enumerate(self.variables)
                if acc == "Brokerage" and t in self.bond_types
            ]
            if idxs:
                constraints.append(
                    cp.sum(cp.hstack([x[i] for i in idxs]))
                    >= self.brokerage_min_non_equity
                )

        # ----- Minimum equity % in non-brokerage accounts -----
        if self.min_equity_pct_non_brokerage > 0:
            for acc_name, acc in self.accounts.items():
                if acc_name == "Brokerage":
                    continue

                idxs = [
                    i
                    for i, (a, t) in enumerate(self.variables)
                    if a == acc_name and t == self.equity_type
                ]

                if idxs:
                    constraints.append(
                        cp.sum(cp.hstack([x[i] for i in idxs]))
                        >= self.min_equity_pct_non_brokerage * acc["amount"]
                    )

        # ----- Strict positivity -----
        for i in range(self.n_vars):
            constraints.append(x[i] >= self.min_allocation)

        # ----- Solve -----
        prob = cp.Problem(objective, constraints)
        prob.solve(solver=cp.OSQP)

        if prob.status not in ("optimal", "optimal_inaccurate"):
            raise ValueError(f"Optimization failed: {prob.status}")

        # ----- Results -----
        allocation = {acc: {} for acc in self.accounts}
        for i, (acc, t) in enumerate(self.variables):
            allocation[acc][t] = x.value[i]

        total_bonds = sum(
            allocation[a].get(b, 0.0)
            for a in allocation
            for b in self.bond_types
        )

        bond_comp = {
            b: sum(allocation[a].get(b, 0.0) for a in allocation) / total_bonds
            for b in self.bond_types
        }

        total_equity = sum(
            allocation[a].get(self.equity_type, 0.0) for a in allocation
        )

        return allocation, bond_comp, total_equity
