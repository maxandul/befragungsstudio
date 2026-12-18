"""Additional report cohorts without changing OE totals or source assignments."""
from core import heads_unit, aggregate, mapped_dimensions
from organisation import oe_path


def leadership_team(sources, children, wave, parent_path=(), dimensions=None):
    records,questions,mappings,aliases,_,exclusions=sources
    people=set()
    paths={tuple(child['path']) for child in children}
    for r in records:
        if r['wave']!=wave:
            continue
        raw=r['raw']
        if heads_unit(raw):
            person=(wave,r['feedback'])
            dims=dimensions[person] if dimensions is not None else mapped_dimensions(r,mappings,aliases)
            if oe_path(dims) in paths:
                people.add(person)
    selected=[r for r in records if (r['wave'],r['feedback']) in people]
    # Members head the child OEs, not this synthetic comparison group.
    rows,participation=aggregate(selected,questions,mappings,aliases,exclusions=exclusions,dimensions=dimensions)
    node=dict(id='leadership-team',unit='Führungsteam',dimension='__leadership_team__',
              path=[*parent_path,('__leadership_team__','Führungsteam')],group_kind='leadership_team')
    return node,rows,people,participation.get(wave,0)


def virtual_units(records, dimensions, wave, nodes, invitations, minimum, leaders=None):
    """The same exact-path cohort as freetext_scope, including empty inventory."""
    from organisation import report_units
    origins = {person: oe_path(dims) for person, dims in dimensions.items() if person[0] == wave}
    if leaders is None:
        leaders = {(wave, r['feedback']) for r in records
                   if r['wave'] == wave and heads_unit(r['raw'])}
    return {n['id']: n for n in report_units(nodes, origins, leaders, minimum, invitations)
            if n['virtual']}


def in_report_branch(node, candidate):
    if node is None:
        return True
    if node.get('virtual'):
        return node['id'] == candidate['id']
    return candidate['path'][:len(node['path'])] == node['path']


def report_unit_name(node):
    if node and node.get('virtual'):
        return node['path'][-1][1] + ' – ' + node['unit']
    return node['unit'] if node else ''
