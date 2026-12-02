"""Constants and the failure helper of the setup state helper."""
import re

from runtime_context import Failure


MANIFEST_KEYS = {'schema_version', 'product', 'requires_marketplace', 'derived'}


SYNC_KEYS = {'schema_version', 'files', 'removed'}


HASH_HINT = ' (run make build-skeleton-hashes in the Plugin Manager repository)'


# A folder without configuration evidence and without plugin.json/marketplace.json is a valid target when it holds
# nothing but these top-level entries (names only; .git and .idea are never opened). CLAUDE.md is the one skeleton
# file allowed before the configuration: it is the same for every kind (R13) and later meets the sync rules (R12).
BASE_ENTRIES = ('.git', '.idea', '.gitignore', '.project', 'CLAUDE.md')


PROJECT_ENTRIES = ('operator.json', 'plugins', 'review')


IGNORE_RULES = ('/.project/operator.json', '/.project/review/')  # setup keeps exactly these lines in .gitignore (R11)


OLD_LOCK_PATH = '.project/plugin.skeleton.lock.json'  # former location: unsupported, never read or migrated


EVIDENCE_PATH = '.project/plugins/{plugin}/config.json'


SKELETON_PATH = '.project/plugins/{plugin}/skeleton.json'


EVIDENCE_KEYS = {'schema_version', 'plugin', 'kind', 'artifact', 'configured_at', 'marketplace'}


EVIDENCE_VERSION = 2


LOCAL_PATH = '.project/plugins/{plugin}/local.json'  # ignored, machine-specific: path of the one marketplace checkout


LOCAL_KEYS = {'schema_version', 'marketplace_path'}


TIMESTAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z')


LANGUAGE_PATH = '.project/operator.json'


NAME = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')


SHA256 = re.compile(r'[0-9a-f]{64}')


def from_language_helper(exc):
    """The failure of an error of the operator-language helper: its own code and facts; anything else is not known."""
    code = getattr(exc, 'code', None)
    if isinstance(code, str) and code.startswith('LANGUAGE_'):
        return Failure(code, **getattr(exc, 'facts', {}))
    return Failure('UNKNOWN', detail=str(exc))


def failure_of(exc, wrote):
    """The failure a write phase ends with: a coded failure keeps its code and facts, anything else is not known. `changed` says
    whether this call already wrote something ('unsure': what was written is listed nowhere), else that nothing was changed."""
    known = exc if isinstance(exc, Failure) else from_language_helper(exc)
    if known.code == 'UNKNOWN':
        return Failure('UNKNOWN', **dict(known.facts, changed='unsure'))
    return Failure(known.code, **dict(known.facts, changed='unsure' if wrote else 'none'))


def failure(code, path=None, detail=''):
    """A failure of the state helper: the message code, the full path the wording names (when it names one) and the technical
    detail, which is never part of the message."""
    facts = {'detail': detail} if detail else {}
    if path is not None:
        facts['path'] = str(path)
    return Failure(code, **facts)


LOCK_VERSION = 2
