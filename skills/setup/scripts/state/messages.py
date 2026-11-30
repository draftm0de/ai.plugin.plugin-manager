"""The Manager's wording of failures and stops (R25, R26) and the texts of the write question (R50).

The layout of a failure lives only in the managed skills/_shared/scripts/messages_base.py (render_failure); this module
extends its catalogue with the Manager's causes. The entry files put that folder on the import path. No state, and no
file access except the optional operator language. A failure with a known code gets its catalogue wording, anything
else the "cause not known" wording; the raw error text is only returned as detail."""
import json
from pathlib import Path

import messages_base

LANGUAGES = messages_base.LANGUAGES
pick = messages_base.pick_language
PLUGIN = messages_base.plugin_name_from(messages_base.__file__)  # read from plugin.json, never a constant

# the actions of the person a message can name
ACTIONS = ('setup', 'docs', 'modify', 'verify')

CHANGED = {
    'none': {'en': 'Nothing was changed.', 'de': 'Es wurde nichts geändert.'},
    'language': {'en': 'The language you chose was saved.', 'de': 'Die Sprache, die du gewählt hast, wurde gespeichert.'},
}
_PLEASE = {'en': 'Please ', 'de': 'Bitte '}

# code -> cause (after "because") and way (after "Please"), per language; {facts} are filled from the failure
_TEXTS = {
    'git_missing': {
        'en': ('Git is not installed or cannot be found', 'install Git'),
        'de': ('Git nicht installiert ist oder nicht gefunden wird', 'installiere Git'),
    },
    'not_a_repository': {
        'en': ('the folder {path} is not recognised as a Git repository',
               'either initialise a Git repository in an IDE (for example VS Code) or run `git init` in a terminal in that folder'),
        'de': ('der Ordner {path} nicht als Git-Repository erkannt wird',
               'initialisiere entweder in einer IDE (zum Beispiel VS Code) ein Git-Repository oder führe in einem Terminal in diesem Ordner `git init` aus'),
    },
    'no_repository': {
        'en': ('the folder {path} is not recognised as a Git repository and has no GitHub address yet', 'run this in that folder (in a terminal or an IDE such as VS Code)'),
        'de': ('der Ordner {path} nicht als Git-Repository erkannt wird und noch keine GitHub-Adresse hat', 'führe in diesem Ordner aus (im Terminal oder in einer IDE wie VS Code)'),
    },
    'no_origin': {
        'en': ('the folder {path} has no GitHub address yet', 'run this in that folder (in a terminal or an IDE such as VS Code)'),
        'de': ('der Ordner {path} noch keine GitHub-Adresse hat', 'führe in diesem Ordner aus (im Terminal oder in einer IDE wie VS Code)'),
    },
    'inside_repository': {
        'en': ('the folder {path} lies inside the Git repository {root}', 'choose the folder that is itself the repository'),
        'de': ('der Ordner {path} im Git-Repository {root} liegt', 'wähle den Ordner, der selbst das Repository ist'),
    },
    'address_not_plain': {
        'en': ('the address {address} is not a plain GitHub address',
               'use the form `https://github.com/<owner>/<name>.git`, without user name or password'),
        'de': ('die Adresse {address} keine einfache GitHub-Adresse ist',
               'verwende die Form `https://github.com/<owner>/<name>.git`, ohne Benutzername und Passwort'),
    },
    'address_differs': {
        'en': ('the given address {address} differs from the GitHub address of the folder ({origin})',
               'use the address of the folder, or change the GitHub address of the folder first'),
        'de': ('die angegebene Adresse {address} von der GitHub-Adresse des Ordners ({origin}) abweicht',
               'verwende die Adresse des Ordners oder ändere zuerst die GitHub-Adresse des Ordners'),
    },
    'other_content': {
        'en': ('the folder {path} already holds other files that are not part of a plugin',
               'either start in an empty folder or move the other files out of the folder'),
        'de': ('der Ordner {path} bereits andere Dateien enthält, die nicht zu einem Plugin gehören',
               'beginne entweder in einem leeren Ordner oder verschiebe die anderen Dateien aus dem Ordner'),
    },
    'existing_differs': {
        'en': ('some files in {path} already exist with other content',
               'keep them as they are, or choose by hand which version stays (the setup asks for each file)'),
        'de': ('einige Dateien in {path} bereits mit anderem Inhalt vorhanden sind',
               'behalte sie, wie sie sind, oder entscheide von Hand, welche Fassung bleibt (das Setup fragt bei jeder Datei nach)'),
    },
    'unsupported_format': {
        'en': ('the file {path} has a format this version does not read',
               'move or rename the file (the Manager never converts or deletes it)'),
        'de': ('die Datei {path} ein Format hat, das diese Version nicht liest',
               'verschiebe die Datei oder benenne sie um (der Manager wandelt sie nie um und löscht sie nie)'),
    },
    'unsupported_distribution': {
        'en': ('the file {path} uses the entry {key}, which this version does not read',
               'rename that entry in the file to io.draftmode.distribution and leave its content as it is'),
        'de': ('die Datei {path} den Eintrag {key} verwendet, den diese Version nicht liest',
               'benenne diesen Eintrag in der Datei in io.draftmode.distribution um und lass seinen Inhalt unverändert'),
    },
    'not_configured': {
        'en': ('this folder is not configured yet', 'run /{plugin}:setup (in Codex: ${plugin}:setup) first'),
        'de': ('dieser Ordner noch nicht konfiguriert ist', 'führe zuerst /{plugin}:setup (in Codex: ${plugin}:setup) aus'),
    },
    'invalid_name': {
        'en': ('the technical name is not valid', 'give a name in lowercase kebab-case (letters, digits and single hyphens, for example `my-plugin`)'),
        'de': ('der technische Name nicht gültig ist', 'gib einen Namen in Kleinbuchstaben mit Bindestrichen an (Buchstaben, Ziffern und einzelne Bindestriche, zum Beispiel `mein-plugin`)'),
    },
    'empty_display_name': {
        'en': ('the display name is empty', 'give a display name'),
        'de': ('der Anzeigename leer ist', 'gib einen Anzeigenamen an'),
    },
    'empty_description': {
        'en': ('the description is empty', 'give a description'),
        'de': ('die Beschreibung leer ist', 'gib eine Beschreibung an'),
    },
    'nothing_to_change': {
        'en': ('no change was given', 'give a name, a display name or a description'),
        'de': ('keine Änderung angegeben wurde', 'gib einen Namen, einen Anzeigenamen oder eine Beschreibung an'),
    },
    'template_base': {
        'en': ('the installed Plugin Manager is incomplete or damaged: its templates do not fit together',
               'update or reinstall the Plugin Manager and open a new session'),
        'de': ('der installierte Plugin Manager unvollständig oder beschädigt ist: Seine Vorlagen passen nicht zusammen',
               'aktualisiere oder installiere den Plugin Manager neu und öffne eine neue Sitzung'),
    },
    'no_decision': {
        'en': ('there is no open question for the file {path}', 'call /{plugin}:setup (in Codex: ${plugin}:setup) and say which kept file you want to take back'),
        'de': ('es zur Datei {path} keine offene Entscheidung gibt', 'rufe /{plugin}:setup (in Codex: ${plugin}:setup) auf und nenne die behaltene Datei, die du zurückhaben willst'),
    },
    'stale_decision': {
        'en': ('the file {path} changed after the question was asked', 'answer the question again for the current state'),
        'de': ('sich die Datei {path} geändert hat, seit die Frage gestellt wurde', 'beantworte die Frage für den aktuellen Stand neu'),
    },
    'gate_closed': {
        'en': ('this folder is not set up yet, or only partly ({reason})', 'run /{plugin}:setup (in Codex: ${plugin}:setup) first'),
        'de': ('dieser Ordner noch nicht oder nur teilweise eingerichtet ist ({reason})', 'führe zuerst /{plugin}:setup (in Codex: ${plugin}:setup) aus'),
    },
    'UNKNOWN': {
        'en': ('the cause is not known (an unexpected error)',
               'either call the same skill again (it checks the state first, so repeating is safe) or run `/{plugin}:verify` (in Codex: `${plugin}:verify`) for a read-only check of the folder'),
        'de': ('die Ursache nicht bekannt ist (ein unerwarteter Fehler)',
               'rufe entweder denselben Skill erneut auf (er prüft zuerst den Zustand, Wiederholen ist also sicher) oder führe `/{plugin}:verify` (in Codex: `${plugin}:verify`) für eine reine Lese-Prüfung des Ordners aus'),
    },
}

# fixes that are shell commands: shown in one code block after the request, followed by the sentence in AFTER
_REMOTE = 'git remote add origin https://github.com/<owner>/{repo}.git'
COMMANDS = {'no_repository': ('git init', _REMOTE), 'no_origin': (_REMOTE,)}
_NOT_YET = {'en': 'The repository does not have to exist on GitHub yet.', 'de': 'Das Repository muss auf GitHub noch nicht existieren.'}
AFTER = {'no_repository': _NOT_YET, 'no_origin': _NOT_YET}

# the shared catalogue (language helper, bad call) plus the Manager's causes; its own "not known" wording replaces the base one
CATALOGUE = dict(messages_base.BASE_CATALOGUE)
for _code, _texts in _TEXTS.items():
    CATALOGUE[_code] = {'cause': {lang: _texts[lang][0] for lang in LANGUAGES},
                        'fix': {lang: _PLEASE[lang] + _texts[lang][1] for lang in LANGUAGES}}
    if _code in COMMANDS:
        CATALOGUE[_code].update(commands=COMMANDS[_code], after=AFTER[_code])

# state-helper conflicts (Conflict.code) that are known causes; every other conflict is not known
FILE_CODES = ('no_decision', 'stale_decision')  # their {path} is the file, not the folder
LANGUAGE_CODES = tuple(code for code in messages_base.BASE_CATALOGUE if code.startswith('LANGUAGE_'))  # {path} is the file
CONFLICT_CODES = {'no_decision': 'no_decision', 'stale_decision': 'stale_decision', 'template_base': 'template_base', 'not_fresh': 'other_content', 'config_format': 'unsupported_format', 'not_configured': 'not_configured'}

# R50: the question before the skeleton flow writes, the answer to "no" and the list of what was written
WRITE = {
    'en': {'ask': 'I would like to change file(s):', 'may': 'May I write?', 'declined': 'Nothing was changed. Call /{plugin}:setup (in Codex: ${plugin}:setup) again when I may write.',
           'create': 'create', 'change': 'change', 'delete': 'delete',
           'updated': 'I updated:', 'created': 'I created:', 'removed': 'I removed:'},
    'de': {'ask': 'Ich möchte Datei(en) ändern:', 'may': 'Darf ich schreiben?', 'declined': 'Es wurde nichts geändert. Rufe /{plugin}:setup (in Codex: ${plugin}:setup) erneut auf, wenn ich schreiben darf.',
           'create': 'anlegen', 'change': 'ändern', 'delete': 'löschen',
           'updated': 'Aktualisiert habe ich:', 'created': 'Neu angelegt habe ich:', 'removed': 'Entfernt habe ich:'},
}


def write_request(entries, language=None):
    """The question naming every file that is about to be written; `entries` are (path, create|change|delete)."""
    if not entries:
        return None
    words = WRITE[pick(language)]
    lines = ['* %s (%s)' % (path, words[action]) for path, action in sorted(entries)]
    return '\n\n'.join((words['ask'], '\n'.join(lines), words['may']))


def write_declined(language=None):
    return WRITE[pick(language)]['declined'].format(plugin=PLUGIN)


def write_result(updated=(), created=(), removed=(), language=None):
    """The files that were written, one list per kind of change; None when nothing was written."""
    words = WRITE[pick(language)]
    blocks = [words[key] + '\n' + '\n'.join('- ' + path for path in sorted(paths))
              for key, paths in (('updated', updated), ('created', created), ('removed', removed)) if paths]
    return '\n\n'.join(blocks) or None


# the gate: why a writing skill stops (the {reason} of gate_closed)
GATE_REASONS = {
    'en': {'stop': 'something in this folder blocks the setup', 'language': 'the language is not set yet',
           'configure': 'this folder is not configured yet', 'skeleton': 'some required files or settings are missing or outdated',
           'sync': 'a shared file needs your decision'},
    'de': {'stop': 'etwas in diesem Ordner blockiert die Einrichtung', 'language': 'die Sprache ist noch nicht gesetzt',
           'configure': 'dieser Ordner ist noch nicht konfiguriert', 'skeleton': 'einige benötigte Dateien oder Einstellungen fehlen oder sind veraltet',
           'sync': 'eine gemeinsame Datei braucht deine Entscheidung'},
}


class Failure(messages_base.Failure, ValueError):
    """A failure with a catalogue code and the facts the wording needs. Still a ValueError for existing handlers."""

    def __init__(self, code, **facts):
        if code not in CATALOGUE:
            raise KeyError('Unknown failure code: ' + code)
        super().__init__(code, **{key: str(value) for key, value in facts.items()})

    def __str__(self):
        return render_plain(self.code, self.facts) + (' [' + self.facts['detail'] + ']' if 'detail' in self.facts else '')


def saved_language(root):
    """The operator language saved in the folder when the catalogue has it, else None."""
    try:
        text = (Path(root) / '.project' / 'operator.json').read_text(encoding='utf-8')
        saved = json.loads(text).get('operator_language')
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    return saved if saved in LANGUAGES else None


def language_for(root, requested=None):
    """The requested language, else the operator language saved in the folder, else English (never guessed)."""
    return requested if requested in LANGUAGES else pick(saved_language(root))


def render_plain(code, facts, language='en'):
    """Cause and fix in one line, for the text of the exception (not the message to the person)."""
    entry, lang = CATALOGUE[code], pick(language)
    text = entry['cause'][lang] + '; ' + entry['fix'][lang]
    if code in COMMANDS:
        text += ': ' + ', '.join('`%s`' % line for line in COMMANDS[code])
    return text.format_map(_Facts(dict(facts, plugin=PLUGIN)))


class _Facts(dict):
    def __missing__(self, key):
        return '{' + key + '}'


def render(action, code, facts=None, language=None, changed=None, stopped=False):
    """The finished message in the managed layout. `changed` is one of CHANGED; without it a known cause stopped before
    any write, and for a cause that is not known it is not known whether something changed."""
    lang = pick(language)
    if changed in CHANGED:
        sentence = CHANGED[changed][lang]
    else:
        sentence = messages_base.LAYOUT[lang]['unsure' if code == 'UNKNOWN' else 'nothing']
    return messages_base.render_failure(CATALOGUE, code, lang, PLUGIN, action, changed=sentence, stopped=stopped, **(facts or {}))


def gate_message(action, next_state, language=None):
    """The stop of a writing skill at a closed gate."""
    lang = pick(language)
    reason = GATE_REASONS[lang].get(next_state, GATE_REASONS[lang]['stop'])
    return render(action, 'gate_closed', {'reason': reason}, lang, changed='none', stopped=True)


def classify(error, folder=None):
    """Catalogue code and facts of an error, or ('UNKNOWN', {}). Only coded failures are known causes."""
    code = getattr(error, 'code', None)
    if isinstance(error, Failure):
        return error.code, dict({'path': str(folder)} if folder else {}, **error.facts)
    if code in LANGUAGE_CODES:
        return code, {'path': str(Path(folder or '.') / getattr(error, 'path', '.'))}
    if code in CONFLICT_CODES:
        own = folder if folder and code not in FILE_CODES else getattr(error, 'path', '.')
        return CONFLICT_CODES[code], {'path': str(own)}
    return 'UNKNOWN', {}


def explain(action, error, language=None, changed=None, folder=None):
    """Message and technical detail for any error. The detail is for the person only on request."""
    code, facts = classify(error, folder)
    return {'message': render(action, code, facts, language, changed),
            'known': code != 'UNKNOWN', 'code': code, 'detail': str(error)}
