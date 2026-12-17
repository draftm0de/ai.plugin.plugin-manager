# Coding Rules for Python

Supplements general.md when an assignment concerns Python.

## Texts for Users

- The rule on fixed messages in general.md applies to .py files.
- An error carries a code and the facts its message needs, such as a path or value, but no
  fully worded sentence.
- The wordings are kept in data files; the message is built from code, facts and language.
- Identifiers and formats may stay in the code, such as codes, keys, paths, command names and
  format patterns.

## Folder Structure

- One package folder per responsibility, so that the responsibility is recognizable from the
  import path.
- The data files of a package, such as its message texts, are kept in its folder.
- No catch-all package for unrelated things, in which, for example, arbitrary helper functions
  end up.

## Layout

- `unknown_test_folder`: a `test_*.py` file lies below `tests/<kind>/` with kind unit, integration, contracts, external or model; subfolders are free, and `tests/fixtures` and `tests/support` hold data and helpers.
- `catch_all_folder`: no folder named common, utils, helpers, misc or shared holds Python source.
