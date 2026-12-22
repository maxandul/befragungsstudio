"""Display historical participation definitions without changing survey results."""


def apply_participation_policy(row, policy, visible=True):
    row=dict(row,rate_mode='',rate_note='')
    if not policy or row.get('ground_ambiguous'):
        return row
    row.update(rate_mode=policy['mode'],rate_note=policy['note'],total=None,
               warning=False,leader_basis_missing=False)
    row['rate']=policy['rate'] if policy['mode']=='published' and visible else None
    return row


def protect_participation(rates, children, minimum):
    """Apply the threshold to each row independently, including the parent."""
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

    return [clean(row) for row in rates], [clean(row) for row in children]
