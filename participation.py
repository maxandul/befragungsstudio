"""Display historical participation definitions without changing survey results."""


def apply_participation_policy(row, policy, visible=True):
    row=dict(row,rate_mode='',rate_note='')
    if not policy or row.get('ground_ambiguous'):
        return row
    row.update(rate_mode=policy['mode'],rate_note=policy['note'],total=None,
               warning=False,leader_basis_missing=False)
    row['rate']=policy['rate'] if policy['mode']=='published' and visible else None
    return row


def protect_participation(rates, children, reference_wave, minimum):
    """Return recipient-safe counts and complementary suppressions.

    A rate is not an independent disclosure: hide it whenever either of its
    counts is hidden. Protect a small remainder of a displayed parent total
    even when the missing residual has no usable invitation basis.
    """
    def clean(row):
        row=dict(row)
        if row.get('n') is not None and row['n'] < minimum:
            row['n']=None
            row['small']=True
        if row.get('total') is not None and 0 < row['total'] < minimum:
            row['total']=None
            row['small_total']=True
        if row.get('n') is None or row.get('total') is None:
            if row.get('rate_mode')!='published' or row.get('n') is None:
                row['rate']=None
        if row.get('warning'):
            row['rate']=None
            if row.get('n') is None:
                row['warning']=False
        return row

    rates=[clean(r) for r in rates]
    children=[clean(r) for r in children]
    parent=next((r for r in rates if r['wave']==reference_wave),{})
    hidden_comparisons=set()
    def hide(row):
        row.update(n=None,total=None,rate=None,complementary=True,rate_note='',warning=False)
        hidden_comparisons.add(row['unit'])

    # Parent minus all exact siblings must not reveal a small residual.
    # A historical published rate has no recoverable counts in the table.
    for field in ('n','total'):
        if parent.get(field) is None or parent.get('rate_mode')=='published':
            continue
        shown=[r for r in children if r.get(field) is not None and r.get('rate_mode')!='published']
        remainder=parent[field]-sum(r[field] for r in shown)
        withheld=len(shown)<len(children)
        if shown and 0 <= remainder < minimum and (withheld or remainder>0):
            # Complementary row may be large; never falsely label it n < minimum.
            candidate=min(shown,key=lambda r:(r['unit'] in {'Führungsteam','Direkt unterstellte Mitarbeitende'},r[field],r['unit']))
            hide(candidate)
    return rates,children,hidden_comparisons
