"""Organisationspfade aus der gemeinsamen Lookup-Liste, ohne Antwortdaten umzuschreiben."""
import hashlib
import json

# Fachliche Reihenfolge: RAV-Gruppen stehen oberhalb ihrer Abteilungen/RAV.
LEVELS = [('Amt','Amt'), ('Bereich','Bereich'), ('RAV Gruppe','RAV_Gruppe'),
          ('Abteilung','Abteilung'), ('RAV','RAV'), ('Team','Team')]

# AFM: Amtsleitung und Assistenz sind gemeinsam in AFM AL (520AL) erfasst.
# Nur die Amtsleitung gehört fachlich zur Leitungsrolle des Amtes.
EMBEDDED_LEADERS = {
    (('Amt','AFM'),): (('Amt','AFM'), ('Abteilung','AFM AL')),
}


def effective_leader_dimensions(dimensions):
    """The physical assignment of non-leaders and imported data stays intact."""
    path = oe_path(dimensions)
    for parent, child in EMBEDDED_LEADERS.items():
        if path == child:
            return {k:v for k,v in dimensions.items() if k not in {d for d,_ in child[len(parent):]}}
    return dimensions


def embedded_leader_count(path, ground_leaders):
    """Confirmed overlap of parent and child head counts, or unknown (None)."""
    child = EMBEDDED_LEADERS.get(tuple(path))
    if child is None:
        return 0
    parent_count = ground_leaders.get(tuple(path)[-1])
    child_count = ground_leaders.get(child[-1])
    return parent_count if parent_count == child_count == 1 else None


def tree(entries, observed=()):
    nodes = {}
    for entry in list(entries) + list(observed):
        path = []
        for dimension, column in LEVELS:
            value = str(entry.get(column, entry.get(dimension, ''))).strip()
            if not value:
                continue
            path.append((dimension, value))
            token = hashlib.sha256(json.dumps(path, ensure_ascii=False).encode()).hexdigest()[:24]
            parent_path = path[:-1]
            parent = hashlib.sha256(json.dumps(parent_path, ensure_ascii=False).encode()).hexdigest()[:24] if parent_path else ''
            nodes.setdefault(token, dict(id=token, parent=parent, dimension=dimension, unit=value,
                                        path=list(path), label=' / '.join(v for _,v in path), depth=len(path)-1))
    return sorted(nodes.values(), key=lambda n: n['path'])


def oe_path(dimensions):
    return tuple((dimension, dimensions[dimension])
                 for dimension, _ in LEVELS if dimensions.get(dimension))


def matches(dims, path):
    return all(dims.get(dimension) == value for dimension, value in path)


def organisation_entries(c, date=''):
    version=c.execute('SELECT entries FROM organisation_history WHERE valid_from<=? ORDER BY valid_from DESC LIMIT 1',
                      (date or '9999-12-31',)).fetchone()
    return json.loads(version[0]) if version else [json.loads(r[0]) for r in c.execute('SELECT attributes FROM organisation ORDER BY code')]


DIRECT_LABEL = 'Direkt unterstellte Mitarbeitende'


def report_units(nodes, origins, leaders, minimum, invitations):
    """Join invitation-defined virtual units to exact-path participation."""
    from collections import defaultdict
    members = defaultdict(set)
    direct = defaultdict(set)
    for person, path in origins.items():
        head = person in leaders
        for depth in range(1, len(path) + 1 - int(head)):
            members[path[:depth]].add(person)
        if not head:
            direct[path].add(person)

    for node in nodes:
        path = tuple(node['path'])
        participants = members[path]
        if len(participants) >= minimum:
            yield dict(node, virtual=False, members=participants, reportable=True)
        if path in invitations:
            invited = invitations[path]
            n = len(direct[path])
            reportable = minimum <= n <= invited
            yield dict(id=node['id'] + '-direct', parent=node['id'],
                       dimension='__direct__', unit=DIRECT_LABEL, path=list(path),
                       depth=node['depth'] + 1, label=node['label'] + ' / ' + DIRECT_LABEL,
                       virtual=True, members=direct[path], invited=invited,
                       reportable=reportable, inconsistent=n > invited,
                       rate=100 * n / invited if reportable else None)
