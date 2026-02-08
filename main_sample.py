from optimizer import PortfolioOptimizer

if __name__ == "__main__":
    accounts = {
        '401k': {
            'amount': 75.73,
            'allowed_bonds': ['VGIT'],
            'allowed_equities': ['EQUITY']
        },
        'IRA': {
            'amount': 2.0,
            'allowed_bonds': ['VTIP', 'VGIT', 'IGOV', 'VTES'],
            'allowed_equities': ['EQUITY']
        },
        'HSA': {
            'amount': 4.6,
            'allowed_bonds': ['VTIP', 'VGIT', 'IGOV', 'VTES'],
            'allowed_equities': ['EQUITY']
        },
        'Brokerage': {
            'amount': 50.54,
            'allowed_bonds': ['VTES', 'IGOV'],
            'allowed_equities': ['EQUITY']
        }
    }

    # Tail Scenarios (most to least likely)
    # 1. Valuation collapse for equities
    # 2. Loss of reserve status for USD
    # 3. Stagflation in the US
    # 4. Inflationary default or currency debasement (printing money to pay debts)

    target_bond_types = {
        'VGIT': 0.30,  # intermediate-term US Treasuries; helps with #1
        'VTES': 0.20,  # short-term munis; tax efficient shock absorber with managed credit risk
        'VTIP': 0.30,  # TIPS for inflation/monetary debasement; helps with #3 and #4
        'IGOV': 0.20  # foreign bond exposure for USD tail risk; helps #2
    }

    optimizer = PortfolioOptimizer(
        target_bond_pct = 0.19,
        accounts = accounts,
        target_bond_types = target_bond_types,
        tax_rate = 0.37,
        tolerance = 0.01,
        min_allocation = 0.0,
        brokerage_min_non_equity = 5.0,
        min_equity_pct_non_brokerage = 0.40,  # ≥40% equity in 401k/IRA/HSA
        igov_brokerage_penalty = 1.0,  # Adjust this value to control strength
        l1_weight = 1,  # small L1 penalty to collapse tiny allocations
        l1_threshold = 0.5e-3  # dollar allocations smaller than this get squashed to 0
    )

    allocation, bond_comp, equity_total = optimizer.optimize()

    print("\n=== Allocation by Account ===")
    for acc, holdings in allocation.items():
        acct_total = accounts[acc]['amount']
        equity_val = holdings.get('EQUITY', 0.0)
        equity_pct = equity_val / acct_total if acct_total > 0 else 0.0

        print(f"\n{acc}:")
        for asset, value in holdings.items():
            print(f"  {asset:6s}: {value:8.2f}")

        print(f"  {'Equity %':6s}: {equity_pct:8.2%}")

    print("\n=== Portfolio Bond Composition ===")
    for b, pct in bond_comp.items():
        print(f"{b}: {pct:.2%}")

    total_portfolio = sum(a['amount'] for a in accounts.values())
    print(f"\nTotal Equity Allocation: {equity_total:.2f} ({equity_total / total_portfolio:.2%})")
    print(f"Total Portfolio Value: {total_portfolio:.2f}")
