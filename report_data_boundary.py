"""Explicit, recipient-safe report data; never use display labels as unit IDs."""
from organisation import oe_path

# Keep the fields needed by charts, labels and existing exports. In particular,
# scale frequencies and raw text must never enter offline HTML.
ROW_FIELDS = frozenset({
    'wave', 'canonical', 'label', 'type', 'theme', 'wording', 'n', 'missing',
    'abstentions', 'invalid', 'unanswered', 'mean', 'top2', 'minimum', 'maximum',
    'top_from', 'sort_order', 'mean_ci95', 'top2_ci95', 'complete_population',
})


def quantitative_row(row):
    if row['type'] == 'text':
        raise ValueError('Freitext gehört nicht in quantitative Berichtsdaten.')
    result = {key: value for key, value in row.items() if key in ROW_FIELDS}
    if row['type'] != 'scale':
        result['counts'] = dict(row['counts'])
    return result


def freetext_unit(node, dimension, unit, wave, dimensions, reference_nodes):
    """Resolve the current quantitative selection, failing closed on ambiguity."""
    paths = {oe_path(dims) for (w, _), dims in dimensions.items() if w == wave}
    if not paths:
        return None
    if node:
        # A historical ID must not resolve to a similarly named current unit.
        return node['id'] if any(tuple(node['path']) == p[:len(node['path'])] for p in paths) else None
    if dimension:
        candidates = [n for n in reference_nodes
                      if n['dimension'] == dimension and n['unit'] == unit]
        return candidates[0]['id'] if len(candidates) == 1 else None
    if paths == {()}:
        return 'total'
    # An implicit overall report is equivalent to an office only if EVERY
    # respondent belongs to that office (no missing Amt or second office).
    offices = {p[:1] for p in paths}
    if len(offices) != 1 or not next(iter(offices)) or next(iter(offices))[0][0] != 'Amt':
        return None
    office = next(iter(offices))
    matches = [n for n in reference_nodes if tuple(n['path']) == office]
    return matches[0]['id'] if len(matches) == 1 else None
