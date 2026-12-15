from pathlib import Path


def inside(workspace, reference):
    root = Path(workspace).resolve()
    target = (root / reference).resolve()
    if not target.is_relative_to(root) or target == root:
        raise ValueError('path must remain inside the dedicated workspace')
    # Resolve follows symlinks and junctions before containment is checked.
    return target


def prepare_workspace(workspace):
    root = Path(workspace).resolve()
    for name in ('notes', 'projects', 'chrome-profile', 'evidence', 'jobs', '.claw'):
        target = inside(root, name)
        target.mkdir(parents=True, exist_ok=True)
    return root
