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

    target_bond_types = {
        'VGIT': 0.40,
        'VTES': 0.25,
        'IGOV': 0.10,
        'VTIP': 0.25
    }

    optimizer = PortfolioOptimizer(
        target_bond_pct=0.25,
        accounts=accounts,
        target_bond_types=target_bond_types,
        tax_rate=0.35,
        tolerance=0.05,
        min_allocation=1e-3,
        brokerage_min_non_equity=5.0,  # how much liquidity to maintain (in $) for income crunch
        min_equity_pct_non_brokerage = 0.40  # ≥40% equity in 401k/IRA/HSA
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
