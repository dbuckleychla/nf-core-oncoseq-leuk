#!/usr/bin/env python3
"""Emit shell exports for Nextflow from Terraform outputs; never launch or apply."""
import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
AWS_PARAMS = ('aws_region', 'aws_queue', 'aws_basecall_queue', 'aws_gpu_queue', 'aws_bam_high_queue', 'aws_bam_high_vcpus', 'aws_bam_low_queue', 'aws_bam_low_vcpus', 'aws_job_role',
              'aws_logs_group', 'aws_cli_path')


def read_outputs(terraform_dir, outputs_file=None):
    if outputs_file:
        return json.loads(Path(outputs_file).read_text())
    result = subprocess.run(
        ['terraform', f'-chdir={terraform_dir}', 'output', '-json'],
        check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def setting(outputs, name):
    entry = outputs.get(name)
    if not isinstance(entry, dict) or 'value' not in entry:
        raise ValueError(f'Missing Terraform output {name}; use the full terraform output -json export')
    return entry['value']


def s3_prefix(value, name):
    if not isinstance(value, str):
        raise ValueError(f'Terraform {name} must be an S3 URI')
    uri = urlsplit(value)
    if uri.scheme != 's3' or not uri.netloc or uri.query or uri.fragment:
        raise ValueError(f'Terraform {name} must be an S3 URI')
    return value.rstrip('/')


def build_environment(outputs, queues_only=False):
    if not isinstance(outputs, dict):
        raise ValueError('Terraform outputs must be a JSON object')
    params = setting(outputs, 'nextflow_params')
    if not isinstance(params, dict):
        raise ValueError('Terraform nextflow_params must be an object')
    for name in ('aws_region', 'aws_queue', 'aws_job_role'):
        if not isinstance(params.get(name), str) or not params[name].strip():
            raise ValueError(f'Terraform nextflow_params.{name} is missing or empty')
    if not queues_only:
        work = s3_prefix(setting(outputs, 'work_dir'), 'work_dir')
        out = s3_prefix(params.get('outdir'), 'nextflow_params.outdir')
        metadata = params.get('pipeline_metadata_dir')
        if metadata is not None:
            metadata = s3_prefix(metadata, 'nextflow_params.pipeline_metadata_dir')
    # Old state exports remain high-only until the dual-queue plan is applied.
    params = dict(params)
    if not params.get('aws_bam_high_queue') and params.get('aws_bam_queue'):
        params['aws_bam_high_queue'] = params['aws_bam_queue']
        params['aws_bam_high_vcpus'] = params.get('aws_bam_vcpus') or '32'
    environment = {}
    for name in AWS_PARAMS:
        value = params.get(name)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f'Terraform nextflow_params.{name} must be a nonempty string or null')
        # Explicit empty exports clear values left by a previous stack/session.
        environment['ONCOSEQ_' + name.upper()] = value or ''
    # Clear legacy names so reloading a stack cannot retain a conflicting alias.
    environment['ONCOSEQ_AWS_BAM_QUEUE'] = ''
    environment['ONCOSEQ_AWS_BAM_VCPUS'] = ''
    if not queues_only:
        environment['ONCOSEQ_RESULTS_PREFIX'] = out
        environment['ONCOSEQ_WORK_PREFIX'] = work
        environment['ONCOSEQ_PIPELINE_METADATA_DIR'] = metadata or ''
    return environment


def shell_exports(environment):
    return '\n'.join(f'export {name}={shlex.quote(value)}' for name, value in environment.items()) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        'Load into bash/zsh with: AWS_BATCH_ENV="$(python3 scripts/aws_batch_env.py)" '
        '&& eval "$AWS_BATCH_ENV". Or redirect stdout to a file and source it.'))
    parser.add_argument('--terraform-dir', type=Path, default=ROOT / 'terraform/aws',
                        help='Initialized Terraform directory with the intended state/workspace')
    parser.add_argument('--terraform-outputs', type=Path,
                        help='Saved full terraform output -json export; skips invoking Terraform')
    parser.add_argument('--queues-only', action='store_true',
                        help='Export Batch settings without replacing storage prefixes')
    args = parser.parse_args()
    try:
        outputs = read_outputs(args.terraform_dir, args.terraform_outputs)
        environment = build_environment(outputs, queues_only=args.queues_only)
        # Stdout is exclusively shell-safe exports. A child cannot set its parent's environment.
        print(shell_exports(environment), end='')
    except subprocess.CalledProcessError as error:
        print('Cannot read Terraform outputs; verify the initialized backend, workspace and AWS credentials. No exports were emitted.', file=sys.stderr)
        if error.stderr:
            print(error.stderr.strip(), file=sys.stderr)
        return error.returncode or 1
    except (OSError, ValueError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
