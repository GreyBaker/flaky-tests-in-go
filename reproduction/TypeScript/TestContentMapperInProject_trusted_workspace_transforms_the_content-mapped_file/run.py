import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from _runner import docker_windows_go

RUNS_PER_PROCESS = 100

if __name__ == "__main__":
    docker_windows_go(__file__,
        repository='microsoft/TypeScript',
        revision='0c8f63f745ec8c8243c7d43d13e3f2fe8e04bc53',
        module='tsc',
        package='./internal/project',
        selector='^TestContentMapperInProject$/^trusted_workspace_transforms_the_content-mapped_file$',
        export_paths=['go.work', 'tools/go.mod', 'tools/go.sum',
                      'tsc/go.mod', 'tsc/go.sum', 'tsc/internal'],
        batch=RUNS_PER_PROCESS,
        status='unverified',
    )
