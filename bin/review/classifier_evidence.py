"""Presentation of native classifier paths and scores without re-calling models."""
import math


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def prediction(label, score, **fields):
    return dict(label=label, score=number(score), **fields)


def group(level, rows):
    return dict(level=level, rows=sorted(rows, key=lambda r: (-(r['score'] if r['score'] is not None else -math.inf), str(r['label']))))


def evidence(key, model, top):
    """Keep score namespaces and missing per-node thresholds explicit."""
    hierarchy, groups = [], []
    result = dict(hierarchy=hierarchy, prediction_groups=groups)
    if key == 'alma3':
        native = model.get('result') or {}
        result.update(native_call=(native.get('accepted') or {}).get('classification'),
                      native_status=native.get('status'), decision_rule=(native.get('prediction') or {}).get('decision_rule'))
        for node in native.get('path', []):
            hierarchy.append(prediction(node.get('classification'), node.get('model_score'),
                level=node.get('level'), status=node.get('status'), cutoff=number(node.get('reporting_cutoff'))))
        for level in ('presence', 'lineage', 'family', 'type', 'subtype'):
            head = (model.get('heads') or {}).get(level) or {}
            rows = [prediction(row.get('classification'), row.get('reporting_probability', row.get('probability')),
                        raw_score=number(row.get('probability')), score_kind=row.get('score_kind'),
                        cutoff=number(row.get('cutoff')), passed_cutoff=row.get('passed_cutoff'),
                        accepted_call=row.get('accepted_call')) for row in head.get('probabilities', [])]
            if rows:
                groups.append(group(level, rows))
        result['evidence_note'] = ('Path scores are the native model scores. Prediction tables retain reporting and raw '
            'probabilities separately; conditional, marginal and terminal scores have different meanings. '
            'An implied level can have no model score. Cutoffs are shown only where emitted for that row.')
    elif key == 'optic':
        report = model.get('report') or {}
        result.update(native_call=report.get('call'), native_level=report.get('call_depth'),
                      native_score=number(report.get('call_p')), native_alerts=report.get('alerts') or [])
        for node in report.get('descent', []):
            hierarchy.append(prediction(node.get('node'), node.get('p'), level=node.get('depth'),
                cutoff=number(node.get('tau')), passed_cutoff=node.get('met')))
        rows = model.get('leaf_scores') or model.get('probabilities') or []
        if rows:
            groups.append(group('leaf', [prediction(row.get('class'), row.get('probability'),
                cutoff=number(row.get('cutoff')), accepted_call=row.get('accepted_call'),
                score_kind=model.get('score_kind'), path=' / '.join(row.get('native_path') or [])) for row in rows]))
        result['evidence_note'] = ('The native descent determines the supported call, which may stop at a broad level. '
            'Leaf predictions are shown separately and do not override that call. ' + (model.get('cutoff_semantics') or ''))
    else:
        inference = model.get('inference') or {}
        path = [p for p in top.get('native_path', []) if isinstance(p, dict)]
        for index, node in enumerate(path):
            level = node.get('level_kind')
            score = cutoff = None
            if key == 'marlin' and level in ('lineage', 'group'):
                match = next((r for r in inference.get(level + '_probabilities', []) if r.get('label') == node.get('name')), {})
                score = match.get('probability')
            if index == len(path) - 1:
                score, cutoff = top.get('score'), top.get('cutoff')
            hierarchy.append(prediction(node.get('name'), score, level=level, cutoff=number(cutoff)))
        if key == 'marlin':
            for level in ('lineage', 'group'):
                rows = [prediction(r.get('label'), r.get('probability')) for r in inference.get(level + '_probabilities', [])]
                if rows:
                    groups.append(group(level, rows))
            rows = [prediction(r.get('class_name'), r.get('probability'), cutoff=number(model.get('cutoff')),
                        path=' / '.join(str(r[k]) for k in ('lineage', 'group', 'mcf', 'class_name') if r.get(k)))
                    for r in inference.get('annotated_probabilities', [])]
        else:
            rows = [prediction(r.get('name') or r.get('class'), r.get('probability'),
                        cutoff=number(model.get('diagnostic_threshold')),
                        path=' / '.join(str(v) for v in (r.get('family_name'), r.get('name') or r.get('class')) if v))
                    for r in model.get('probabilities', [])]
        if rows:
            groups.append(group('class' if key == 'marlin' else 'type', rows))
        result['evidence_note'] = ('The hierarchy follows the leading class. Scores for ancestor levels are shown only '
            'when emitted by the model; class scores and cutoffs are not assigned to unscored ancestors.')
    return result
