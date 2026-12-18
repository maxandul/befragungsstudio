"""Reference-wave overview based only on the already disclosed chart rows."""


def overview_cards(cards, waves, reference):
    """Never substitute a historical result for a missing reference-wave result."""
    previous = waves[waves.index(reference)-1] if reference in waves and waves.index(reference)>0 else None
    output = []
    for card in cards:
        current = next((r for r in card['rows'] if r['wave']==reference), None)
        before = next((r for r in card['rows'] if r['wave']==previous), None)
        row = dict(current=current, previous=previous, delta=None, changed=False)
        if current and before and current['type']==before['type']=='scale':
            consistent = all(current.get(k)==before.get(k) for k in ('minimum','maximum','top_from'))
            if consistent and current.get('top2') is not None and before.get('top2') is not None:
                row['delta'] = current['top2']-before['top2']
                row['changed'] = current.get('wording')!=before.get('wording')
        output.append(row)
    return output
