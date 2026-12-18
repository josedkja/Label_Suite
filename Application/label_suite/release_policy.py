"""Reviewed release paths. User data is never part of a release or source upload.

Changing source structure requires reviewing this inventory. The Publisher uses
its own installed policy and runtime provenance, never policy supplied by a ZIP.
"""
from pathlib import Path
from .security import local,bounded_json

SOURCE_FILES=frozenset({
    'label_suite/printer_settings.py',
    'Tests/test_printer_settings.py',
    'label_suite/printer_kit/Guide.txt',
    'label_suite/printer_kit/PrinterKit.py',
    'label_suite/printer_kit/archive.py',
    'label_suite/printer_kit/engine.py',
    'label_suite/printer_kit/native.py',
    'label_suite/printer_kit/protected.py',

    'Docs/AUDIT-FIXES-3.0.27.md',
    'Docs/AUDIT-FIXES-3.0.41.md',
    'Docs/BUILD-WINDOWS.md',
    'Docs/GITHUB-UPDATES.md',
    'Docs/LABEL-DESIGNER.md',
    'Docs/MAILING-IMPORT.md',
    'Docs/PUBLISHER-SOURCE-UPDATES.md',
    'Docs/RUNTIME-PROVENANCE.json',
    'Docs/ThirdParty/QR-ENCODER-LICENSE.txt',
    'Docs/ThirdParty/QR-ENCODER-PROVENANCE.json',
    'Docs/VALIDATION.md',
    'Docs/WINDOWS-ACCEPTANCE.md',
    'Maintainer/Docs/README.md',
    'Maintainer/Tests/test_publisher.py',
    'Maintainer/Tests/test_source_sync.py',
    'Maintainer/publisher_app/__init__.py',
    'Maintainer/publisher_app/credentials.py',
    'Maintainer/publisher_app/publish.py',
    'Maintainer/publisher_app/source_sync.py',
    'Maintainer/publisher_app/ui.py',
    'Media/DKJA-Label-Suite.ico',
    'Media/DKJA-Label-Suite.png',
    'Media/DKJA-Logo.jpg',
    'README.md',
    'Tests/test_alignment_icons.py',
    'Tests/test_audit_3041.py',
    'Tests/test_audit_regressions.py',
    'Tests/test_categories.py',
    'Tests/test_category_stock.py',
    'Tests/test_cleanup_ui.py',
    'Tests/test_components.py',
    'Tests/test_default_label_sizes.py',
    'Tests/test_designer_autosize.py',
    'Tests/test_designer_printers.py',
    'Tests/test_designer_ui.py',
    'Tests/test_editor_workflow.py',
    'Tests/test_inline_qr_ui.py',
    'Tests/test_installer_actions.py',
    'Tests/test_label_designer.py',
    'Tests/test_label_output.py',
    'Tests/test_layout_system.py',
    'Tests/test_mailing_import.py',
    'Tests/test_preview_controls.py',
    'Tests/test_print_preflight.py',
    'Tests/test_printer_defaults.py',
    'Tests/test_qr.py',
    'Tests/test_qr_caption.py',
    'Tests/test_qr_layout.py',
    'Tests/test_release_tools.py',
    'Tests/test_security.py',
    'Tests/test_setup_progress.py',
    'Tests/test_setup_wait.py',
    'Tests/test_shutdown.py',
    'Tests/test_silent_update.py',
    'Tests/test_update_file_locks.py',
    'Tests/test_update_panel.py',
    'Tests/test_updates.py',
    'Tools/Build_Windows_Bundle.bat',
    'Tools/Check_Windows_Runtime.bat',
    'Tools/build_bundle.py',
    'Tools/github_build.py',
    'Tools/github_publish.py',
    'Tools/installer.cmd',
    'Tools/runtime_smoke.py',
    'Tools/verify_python_installer.py',
    'app.pyw',
    'cleanup.pyw',
    'install.pyw',
    'label_suite/__init__.py',
    'label_suite/app.py',
    'label_suite/app_shutdown.py',
    'label_suite/category_ui.py',
    'label_suite/components.py',
    'label_suite/deployment.py',
    'label_suite/designer_files.py',
    'label_suite/designer_library_ui.py',
    'label_suite/help_content.py',
    'label_suite/installer_ui.py',
    'label_suite/label_designer.py',
    'label_suite/label_designer_ui.py',
    'label_suite/label_stock.py',
    'label_suite/layout_library_ui.py',
    'label_suite/mail_batch_ui.py',
    'label_suite/mail_import.py',
    'label_suite/maintenance.py',
    'label_suite/model.py',
    'label_suite/qr.py',
    'label_suite/qr_layout.py',
    'label_suite/qr_layout_ui.py',
    'label_suite/release_policy.py',
    'label_suite/render.py',
    'label_suite/saved_layouts.py',
    'label_suite/security.py',
    'label_suite/setup.py',
    'label_suite/silent_update.py',
    'label_suite/ui_helpers.py',
    'label_suite/update_ui.py',
    'label_suite/updates.py',
    'label_suite/vendor/__init__.py',
    'label_suite/vendor/qrencoder.py',
    'label_suite/windows.py',
    'publisher.pyw',
    'silent_update.pyw',
    'uninstall.pyw',
})
RUNTIME_INSTALLER='python-3.14.11-amd64.exe'
RUNTIME_SHA='6151191bc5710e215e92edd214056313415330105e563c8028b78054539dabae'
ROOT=Path(__file__).absolute().parents[1]

def trusted_runtime():
    """Read the trusted Publisher/build installation's reviewed runtime inventory."""
    path=local(ROOT/'Docs/RUNTIME-PROVENANCE.json')
    with path.open('rb') as stream:raw=stream.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:raise ValueError('Runtime provenance exceeds its limit.')
    try:obj=bounded_json(raw,limit=2*1024*1024)
    except (ValueError,RecursionError):raise ValueError('Runtime provenance is invalid.') from None
    if not isinstance(obj,dict) or obj.get('format')!=2 or obj.get('source_installer')!=RUNTIME_INSTALLER or obj.get('source_installer_sha256')!=RUNTIME_SHA:
        raise ValueError('The official Python 3.14.11 runtime inventory is required. The historical runtime cannot be released as an updated dependency.')
    result=obj.get('files')
    if not isinstance(result,dict) or not result:raise ValueError('Runtime inventory is missing.')
    import re
    from .updates import safe_name
    for name,digest in result.items():
        safe_name(name)
        if not name.startswith('Runtime/') or not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('Invalid reviewed runtime inventory.')
    return result

def screen_source(raw,source=''):
    """Reject likely local identifiers before the upload or repository commit."""
    import re
    if re.search(rb'github_pat_[A-Za-z0-9_]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',raw):
        raise ValueError('Release contains possible credentials.')
    if re.search(rb'(?i)(?:[a-z]:[\\/]+users[\\/]+[^\\/\s]+[\\/]|(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![\w.])|\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b)',raw):
        raise ValueError('Release contains a possible local profile or network address.')
    if re.search(rb'(?i)\b(?:DESKTOP|LAPTOP)-[a-z0-9]{5,}\b',raw):
        raise ValueError('Release contains a possible computer name.')
    for match in re.finditer(rb'(?i)[a-z0-9._%+-]+@([a-z0-9.-]+\.[a-z]{2,})\b',raw):
        if match[1].lower() not in (b'example.com',b'example.org',b'example.net') and not (source=='label_suite/vendor/qrencoder.py' and match[0]==b'iko'+b'@openend.se'):
            raise ValueError('Release contains a possible personal email address.')

def validate_files(files):
    """Reject undeclared paths and runtime bytes, including rehashed private data."""
    if not isinstance(files,dict):raise ValueError('Invalid release file inventory.')
    runtime=trusted_runtime()
    if any(name not in SOURCE_FILES and name not in runtime for name in files):
        raise ValueError('Release contains an unapproved file. Use clean project source without user data, credentials, exports or saved user layouts.')
    if any(files[name]!=runtime[name] for name in files if name in runtime):
        raise ValueError('Runtime does not match the reviewed official runtime provenance.')
    if set(files)!=SOURCE_FILES|runtime.keys():
        raise ValueError('Release is missing reviewed source or runtime files.')
