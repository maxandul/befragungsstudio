"""Grundgesamtheit aus einer lokalen OE-Liste; keine Mitarbeitendendaten im Programmcode."""
from collections import Counter

POPULATION_FIELDS = {
    'Amt': 'Amt', 'Bereich': 'Bereich', 'Abteilung': 'Abteilung',
    'RAV Gruppe': 'RAV_Gruppe', 'RAV': 'RAV', 'Team': 'Team',
}


def population_from_oe(employee_codes, organisation, amt):
    """Eine Quellzeile zählt eine Person. Gleiche OE-Kürzel werden nicht dedupliziert.

    Benannte Ebenen zählen alle Personen mit dem jeweiligen Pfadmerkmal.
    OE-Kürzel zählen separat die direkte Besetzung, ohne vermutete Elternpfade.
    """
    required={'OE_Kürzel', *POPULATION_FIELDS.values()}
    if not required.issubset(organisation.columns):
        raise ValueError('OE-Liste: Es fehlen Spalten: '+', '.join(sorted(required-set(organisation.columns))))
    reference=organisation.fillna('').astype(str).apply(lambda col: col.str.strip())
    if reference['OE_Kürzel'].eq('').any() or reference['OE_Kürzel'].duplicated().any():
        raise ValueError('Die OE-Liste muss pro OE-Kürzel genau einen nicht leeren Eintrag enthalten.')
    lookup=reference.set_index('OE_Kürzel').to_dict('index')
    codes=[str(code).strip() for code in employee_codes]
    if not codes or any(not code for code in codes):
        raise ValueError('Die Mitarbeitendenliste ist leer oder enthält Zeilen ohne OE-Kürzel.')
    unknown=set(codes)-lookup.keys()
    if unknown:
        raise ValueError(f'{len(unknown)} OE-Kürzel aus der Mitarbeitendenliste fehlen im OE-Verzeichnis. '
                         'Die Grundmengen wurden nicht übernommen: '+', '.join(sorted(unknown)))
    if any(not lookup[code]['Amt'] for code in codes):
        raise ValueError('Mindestens eine besetzte OE hat in der OE-Liste kein Amt.')
    rows=[lookup[code] for code in codes if lookup[code]['Amt']==amt]
    if not rows:
        raise ValueError('Die Mitarbeitendenliste enthält keine zugeordneten Personen für das gewählte Amt.')
    target=reference[reference['Amt'].eq(amt)]
    grounds=[dict(dimension='',unit='',total=len(rows))]
    missing={}
    for dimension,column in POPULATION_FIELDS.items():
        counts=Counter(row[column] for row in rows if row[column])
        for unit in sorted(set(target[column])-{''}):
            grounds.append(dict(dimension=dimension,unit=unit,total=counts[unit]))
        missing[dimension]=sum(not row[column] for row in rows)
    direct=Counter(code for code in codes if lookup[code]['Amt']==amt)
    return dict(total=len(rows),input_rows=len(codes),
                by_amt=dict(Counter(lookup[code]['Amt'] for code in codes)),
                missing=missing,grounds=grounds,
                oe_counts={code:direct[code] for code in sorted(target['OE_Kürzel'])})


def direct_invitations(connection, project, wave, entries):
    """Direct invitees per internal OE, before looking at any responses.

    Codes on exactly the same path belong together. Where only aggregate
    grounds exist, subtract immediate children including their own heads.
    A missing child, ambiguous path or unconfirmed head count is not zero.
    """
    import json
    from collections import defaultdict
    from organisation import LEVELS, tree, EMBEDDED_LEADERS, embedded_leader_count

    nodes = tree(entries)
    paths = [tuple(node['path']) for node in nodes]
    children = defaultdict(list)
    multiplicity = Counter(p[-1] for p in paths)
    for path in paths:
        if len(path) > 1:
            children[path[:-1]].append(path)

    args = (project, wave)
    grounds = {(d, u): (total, heads) for d, u, total, heads in connection.execute(
        '''SELECT dimension,unit,g.total,l.total FROM grounds g
           LEFT JOIN ground_leaders l USING(project,wave,dimension,unit)
           WHERE g.project=? AND g.wave=?''', args)}
    codes = dict(connection.execute(
        'SELECT code,total FROM population_oe WHERE project=? AND wave=?', args))
    snapshot = connection.execute(
        'SELECT details FROM population_snapshots WHERE project=? AND wave=?', args).fetchone()
    by_code = defaultdict(list)
    for row in entries:
        path = []
        for dim, column in LEVELS:
            value = str(row.get(column, row.get(dim, ''))).strip()
            if value:
                path.append((dim, value))
        if path and row.get('OE_Kürzel'):
            by_code[row['OE_Kürzel'].strip()].append(tuple(path))
    exact, inclusive = Counter(), Counter()
    complete = bool(codes) and all(len(by_code[k]) == 1 for k in codes)
    if snapshot:
        complete = complete and json.loads(snapshot[0]).get('total') == sum(codes.values())
    if complete:
        for code, count in codes.items():
            path, = by_code[code]
            exact[path] += count
            for depth in range(1, len(path) + 1):
                inclusive[path[:depth]] += count

    groups, issues = {}, {}
    for path, branches in children.items():
        key = path[-1]
        if key not in grounds:
            if exact[path] > 0:
                issues[path] = 'Grundmenge der Einheit fehlt'
            continue
        total, heads = grounds[key]
        if not total:
            continue
        if multiplicity[key] != 1:
            issues[path] = 'Grundmenge nicht eindeutig zuordenbar'
            continue
        if (codes or snapshot) and (not complete or path not in inclusive):
            issues[path] = 'Direkte Besetzungsgrundlage unvollständig'
            continue
        if complete and path in inclusive:
            gross = exact[path]
            if inclusive[path] != total or any(
                    multiplicity[p[-1]] == 1 and p[-1] in grounds
                    and grounds[p[-1]][0] != inclusive[p] for p in branches):
                issues[path] = 'Direkte Besetzung und Grundmengen stimmen nicht überein'
                continue
        else:
            if any(p[-1] not in grounds or multiplicity[p[-1]] != 1 for p in branches):
                issues[path] = 'Grundmenge einer Untereinheit fehlt oder ist mehrdeutig'
                continue
            gross = total - sum(grounds[p[-1]][0] for p in branches)
        # A head physically assigned to a child is already included in that
        # child's ground. Do not subtract that same person from the residual.
        if EMBEDDED_LEADERS.get(path) in branches:
            overlap = embedded_leader_count(path, {k:v[1] for k,v in grounds.items()})
            if overlap is None:
                issues[path] = 'Leitungsanteile von Amt und Amtsleitungs-OE müssen übereinstimmen'
                continue
            heads -= overlap
        if heads is not None and (gross < heads or heads < 0):
            issues[path] = 'Direkte Besetzung und Leitungsanteil widersprechen sich'
            continue
        if gross == 0 or gross == total:
            # No direct employees, or the group would duplicate its parent.
            continue
        if heads is None:
            issues[path] = 'Anzahl eingeladener eigener Leitungspersonen fehlt'
        elif gross > heads:
            groups[path] = gross - heads
    return groups, issues
