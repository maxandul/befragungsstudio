"""Recipient-safe inputs for the original V5 prototype. Never reconstruct suppressed counts."""


def participation_row(row, minimum, label):
    if row.get('complementary'):
        n = invited = rate = 'Nicht ausgewiesen'
    else:
        n = ('–' if row.get('unavailable') else 'Unter '+str(minimum)
             if row.get('n') is None else '–' if row.get('rate_mode')=='published' else str(row['n']))
        invited = ('Nicht ausgewiesen' if row.get('small_total') else '–'
                   if row.get('unavailable') or row.get('rate_mode') else str(row['total'])
                   if row.get('total') is not None else 'Zuordnung nicht eindeutig'
                   if row.get('ground_ambiguous') else 'Leitungsanteil der Grundmenge fehlt'
                   if row.get('leader_basis_missing') else 'Nicht hinterlegt')
        rate = ('–' if row.get('unavailable') else 'Nicht ausgewiesen' if row.get('n') is None
                else f"{row['rate']:.1f} %" if row.get('rate') is not None else '–')
    if row.get('warning'):
        rate += ' · Grundmenge prüfen'
    if row.get('rate_note'):
        rate += ' · '+row['rate_note']
    return [label, n, invited, rate]


def participation_data(ctx):
    minimum = ctx['minimum']
    history = [participation_row(row, minimum, row['wave']) for row in ctx['rates']]
    children = [participation_row(row, minimum, row['unit']) for row in ctx['child_rates']]
    current = next((row[1:] for row in history if row[0] == ctx['reference_wave']), ['–']*3)
    return dict(current=current, history=history, children=children)
