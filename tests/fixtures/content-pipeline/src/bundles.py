"""Validate declared bundle structure; does not inspect actual media."""


def validate(bundle):
    errors = []
    if not isinstance(bundle, dict):
        return ["bundle must be an object"]
    facts = bundle.get("facts")
    if not isinstance(facts, dict) or not facts or any(
        not isinstance(k, str) or not isinstance(v, str) for k, v in facts.items()
    ):
        errors.append("canonical facts must be a nonempty string mapping")
        facts = None
    modules = bundle.get("modules")
    if not isinstance(modules, list) or not modules:
        return errors + ["modules must be a nonempty list"]
    ids = []
    for module in modules:
        if not isinstance(module, dict):
            errors.append("module must be an object")
            continue
        mid = module.get("id")
        if not isinstance(mid, str) or not mid:
            errors.append("module id must be a nonempty string")
        else:
            ids.append(mid)
        if module.get("audio_present") is not True:
            errors.append(f"{mid}: audio must be explicitly present")
        if facts is not None and module.get("facts") != facts:
            errors.append(f"{mid}: facts must match canonical facts")
    if len(set(ids)) != len(ids):
        errors.append("module identifiers must be unique")
    sequence = bundle.get("sequence")
    if not isinstance(sequence, list) or any(not isinstance(x, str) for x in sequence):
        errors.append("sequence must be a list of identifiers")
    elif len(sequence) != len(ids) or set(sequence) != set(ids) or len(set(sequence)) != len(sequence):
        errors.append("sequence must contain every module exactly once")
    return errors
