"""Resolve the local, private source matrix before handing work to the offline tool."""
from collections import defaultdict
from core import heads_unit, MINIMUM, respondent_dimensions
from organisation import DIRECT_LABEL, oe_path, organisation_entries, report_units, tree
from report_text_privacy import TextPartition
from population import direct_invitations
from survey_sources import load_sources
from text_analysis import digest
from wave_analysis import contextual_records


def wave_input(c, pid, wave, default_missing):
    sources, _ = load_sources(c, pid, wave, default_missing)
    date = c.execute("SELECT MIN(NULLIF(date,'')) FROM answers WHERE project=? AND wave=?",
                     (pid, wave)).fetchone()[0]
    entries = organisation_entries(c, (date or '')[:10])
    invitations, issues = direct_invitations(c, pid, wave, entries)
    return sources, entries, invitations, issues


def build(sources, wave, entries=(), invitations=None, issues=None):
    records, questions, mappings, aliases, _, _ = sources
    rows = [r for r in records if r['wave'] == wave]
    dimensions = respondent_dimensions(rows, mappings, aliases)
    origins = {person: oe_path(dims) for person, dims in dimensions.items()}
    leaders = {(wave, r['feedback']) for r in rows if heads_unit(r['raw'])}
    partition = TextPartition(origins, leaders, MINIMUM)
    nodes = tree(entries, dimensions.values())
    # Inventory and analysis are separate. Even a group with no replies exists
    # for participation, but only eligible groups can ever enter an offline job.
    inventory = defaultdict(list)
    units = []
    for node in report_units(nodes, origins, leaders, MINIMUM, invitations or {}):
        if node['virtual']:
            office = tuple(node['path'][:1])
            inventory[office].append(dict(id=node['id'], label=node['label'].rsplit(' / ',1)[0],
                invited=node['invited'], rate=node['rate'], inconsistent=node['inconsistent'],
                participants=len(node['members']) if node['reportable'] else None))
        if node['reportable']:
            units.append(node)
    if origins and not any(origins.values()):
        # A survey without OE dimensions has precisely one common reporting scope.
        units = [dict(id='total', path=[], label='Gesamt', members=set(origins)-leaders,
                      virtual=False)] if len(set(origins)-leaders) >= MINIMUM else []
    inputs = contextual_records(sources, wave=wave, exclude_leaders=False)
    by_person = defaultdict(list)
    for item in inputs:
        person = tuple(item['key'][:2])
        by_person[person].append(item)
        item['parent'] = questions[item['key'][2]].get('text_parent', '')
        item['allowed'] = {}

    # Include empty response slots. A question asked only of a subset (e.g.
    # managers) must not reveal a small eligible group via its origin label.
    audience = defaultdict(set)
    for row in rows:
        q = questions[row['source']]
        if q['type']=='text' and q['include'] and (row['source'],wave) not in sources[5]:
            audience[q['canonical']].add((wave,row['feedback']))
    restricted = {q:people for q,people in audience.items() if len(people)<len(origins)}
    unit_ids = {u["id"] for u in units}
    report_paths = {tuple(u['path']) for u in units if not u['virtual']}
    reports = {}
    for unit in units:
        path = tuple(unit['path'])
        members = unit['members']
        office = tuple(path[:1])
        scope = unit['id']
        reports[scope] = dict(label=unit['label'], participants=len(members),
                              office=office, virtual=unit['virtual'], path=path)
        recipients = defaultdict(set)
        for person in members:
            cohort = partition.membership.get(person)
            if cohort is None:
                continue
            kind = partition.kinds[cohort]
            anchor = cohort if kind == 'ordinary' else cohort[:-1]
            if anchor[:len(path)] != path or (unit['virtual'] and
                                               (kind != 'ordinary' or anchor != path)):
                continue
            # A pooled cohort stays indivisible. Only name a child when the
            # entire cohort is already eligible for that child's report.
            child = anchor[:len(path)+1]
            if len(anchor)>len(path) and child in report_paths:
                origin = child[-1][1]
            elif kind == 'adhoc' or len(anchor)>len(path):
                origin = 'ad hoc'
            elif kind == 'leadership':
                origin = 'Führungsteam'
            elif not unit['virtual'] and scope + '-direct' in unit_ids:
                origin = DIRECT_LABEL
            else:
                origin = ''
            recipients[child,origin].add(person)

        for (_,origin), people in recipients.items():
            masked = {q for q,eligible in restricted.items() if len(people & eligible)<MINIMUM}
            for person in people:
                for item in by_person[person]:
                    item['allowed'][scope] = 'ad hoc' if item['canonical'] in masked else origin

    # Build independent jobs even when one project contains several offices.
    offices = {}
    for scope, unit in reports.items():
        office = unit['office']
        offices.setdefault(office, dict(reports={}, sources=[]))['reports'][scope] = unit
    for item in inputs:
        office = origins[tuple(item['key'][:2])][:1]
        if office in offices:
            offices[office]['sources'].append(item)
    for office in sorted(set(inventory) | {path[:1] for path in (issues or {})}):
        offices.setdefault(office, dict(reports={}, sources=[]))
    # Actual organisational height includes non-reportable nodes and virtual
    # direct reports; retain this separately from the legacy format-4 hash.
    hierarchy = {n['id']: dict(parent=n['parent'], label=n['label'],
                              virtual=False, reportable=n['id'] in reports)
                 for n in nodes}
    for node in report_units(nodes, origins, leaders, MINIMUM, invitations or {}):
        if node['virtual']:
            hierarchy[node['id']] = dict(parent=node['parent'], label=node['label'],
                                         virtual=True, reportable=node['id'] in reports)
    if 'total' in reports:
        hierarchy['total'] = dict(parent='', label='Gesamt', virtual=False, reportable=True)
    for office, bundle in offices.items():
        roots = {n['id'] for n in nodes if tuple(n['path'][:1]) == office and not n['parent']}
        if not office and 'total' in reports:
            roots.add('total')
        def belongs(key):
            while hierarchy[key]['parent']:
                key = hierarchy[key]['parent']
            return key in roots
        bundle['tree'] = {k:v for k,v in hierarchy.items() if belongs(k)}
        bundle['label'] = office[0][1] if office else 'Gesamt'
        bundle['direct_groups'] = inventory[office]
        bundle['issues'] = [(' / '.join(name for dim,name in path), reason)
                            for path,reason in (issues or {}).items() if path[:1] == office]
        local = bundle['sources']
        bundle['content_hash'] = digest([{k:v for k,v in r.items() if k not in ('allowed','label')}
                                         for r in local])
        membership = sorted((p, path, p in leaders) for p, path in origins.items() if path[:1] == office)
        bundle['scope_hash'] = digest([MINIMUM, membership, bundle['reports'],
                                       [(r['key'], r['allowed']) for r in local]])
        bundle['bottom_up_scope_hash'] = digest([bundle['scope_hash'], bundle['tree']])
    return offices
