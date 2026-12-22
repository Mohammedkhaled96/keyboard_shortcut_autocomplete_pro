# Keyboard Shortcut Autocomplete Professional for NVDA

[![Build add-on](https://github.com/Mohammedkhaled96/keyboard_shortcut_autocomplete_pro/actions/workflows/build.yml/badge.svg)](https://github.com/Mohammedkhaled96/keyboard_shortcut_autocomplete_pro/actions/workflows/build.yml)
[![Latest release](https://img.shields.io/github/v/release/Mohammedkhaled96/keyboard_shortcut_autocomplete_pro?label=download)](https://github.com/Mohammedkhaled96/keyboard_shortcut_autocomplete_pro/releases/latest)
![NVDA](https://img.shields.io/badge/NVDA-2019.3%2B-5A2D82)
![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-GPL%20v2-blue)

**Version:** 1.1.4  
**Author:** Mohammed Khaled Mahmoud <mohammed.khaled.mahmoud1996@gmail.com>  
**License:** GNU GPL v2

## Description

Keyboard Shortcut Autocomplete Professional is a text expansion add-on for NVDA. Type a short abbreviation, press `NVDA+E`, and the add-on replaces it with the full text you saved for it. It saves typing time and avoids typing errors.

## Key Features

- **Text expansion**: Replace a shortcut with its full text with one key press
- **Shortcuts with spaces**: Shortcuts can be more than one word, such as "السلام عليكم"
- **Manager dialog**: Add, edit, delete, search, import and export shortcuts
- **Multi-language support**: Works with English, Arabic, Turkish and other languages
- **Live hints**: In standard Windows edit boxes, NVDA tells you when you have typed a shortcut
- **Undo**: Put the shortcut back if you expanded it by mistake
- **Thread-safe**: Shortcuts are saved safely even when several commands run at once
- **Your clipboard is kept**: The text you copied is put back after each expansion

## Requirements

- NVDA 2019.3 or later
- Compatible with NVDA 2026.1, which changed how add-ons work, and later versions up to NVDA 2026.3.3

## Installation

1. Download the latest `.nvda-addon` file from the [Releases page](https://github.com/Mohammedkhaled96/keyboard_shortcut_autocomplete_pro/releases/latest)
2. Press Enter on the file while NVDA is running. In NVDA 2023.2 and later you can also open the NVDA menu, choose Tools > Add-on Store, and choose "Install from external source"
3. Choose Yes to install, then choose to restart NVDA
4. If version 1.1.1 of this add-on is still installed, NVDA asks a few seconds after it starts whether to remove that older copy. Choose "Remove older copy", then restart NVDA again. Your shortcuts are kept

## Quick Start Guide

### Basic Usage

1. **Expand a shortcut**: Type the shortcut, then press `NVDA+E`. You do not need to select it. The cursor can be right after the shortcut or anywhere inside it
2. **Undo an expansion**: Press `NVDA+Shift+E` right after expanding, before you type or move the cursor
3. **Manage shortcuts**: Press `NVDA+Shift+K` to add, edit or delete shortcuts
4. **Turn expansion on or off**: Press `NVDA+Alt+Shift+K`

### Example Shortcuts

The add-on comes with shortcuts you can use, change or delete, including:

- `ty` → "thank you"
- `brb` → "be right back"
- `asap` → "as soon as possible"
- `ISA` → "In Shaa Allah"
- `moh@` → "mohammed.khaled.mahmoud1996@gmail.com"
- `السلام عليكم` → "السلام عليكم ورحمة الله وبركاته"
- `اللهم صل` → "اللهم صل وسلم على نبينا محمد"

Press `NVDA+Shift+L` to hear the full list.

## How Expansion Works

- **What counts as the shortcut**: The add-on takes the text around the cursor up to the nearest space or line break. Punctuation typed right after a shortcut becomes part of it, so `brb.` does not expand. Expand first, then type the punctuation
- **Capital letters matter**: `ISA` and `isa` are different shortcuts
- **Shortcuts with spaces**: A shortcut such as "السلام عليكم" expands when the cursor is in any of its words. The whole phrase must be typed, and it must not be joined to other text
- **What you hear**: After expanding, NVDA reads the full text
- **The clipboard**: The add-on pastes the full text through the clipboard. The text that was on the clipboard is put back after the paste, unless you copy something else in the meantime. If the clipboard was empty, or held something other than text such as a picture or copied files, the expanded text stays on the clipboard
- **Edit boxes that do not report the text around the cursor**: The add-on then uses the end of the text in the edit box, so the shortcut must be at the very end of the text

## Complete Keyboard Commands

| Command | Key | Description |
|---------|-----|-------------|
| Expand Shortcut | `NVDA+E` | Replaces the shortcut at the cursor with its full text |
| Undo Expansion | `NVDA+Shift+E` | Puts back the shortcut of the last expansion, and NVDA says "Restored" followed by the shortcut. Works once, and only while the cursor is right after the expanded text |
| Show Shortcut Info | `NVDA+Shift+S` | Says what the shortcut at the cursor expands to, without changing the text |
| List All Shortcuts | `NVDA+Shift+L` | Opens a list of all shortcuts. Choose one and press Enter to hear it. Nothing is typed |
| Open Manager | `NVDA+Shift+K` | Opens the shortcuts manager |
| Turn On or Off | `NVDA+Alt+Shift+K` | Turns expansion on or off. The setting is kept after NVDA restarts |

To change these keys, open the NVDA menu, choose Preferences > Input gestures, and look under "Keyboard Shortcut Autocomplete Pro".

### Messages You May Hear

- **"... is not a shortcut"**: The text at the cursor is not in your shortcuts list
- **"No word at cursor"**: The cursor is on a space or an empty line
- **"Keyboard shortcuts are disabled"**: Expansion is turned off. Press `NVDA+Alt+Shift+K` to turn it on
- **"Nothing to undo"**: No expansion has been made yet, or the last one was already undone
- **"The text before the cursor is not the last expansion"**: Undo only works with the cursor right after the expanded text
- **"Failed to expand shortcut"**: The edit box did not let the add-on replace the text

## Manager Dialog

Press `NVDA+Shift+K` to open it. Every change is saved immediately, so there is no OK or Cancel button. Close it with the Close button or Escape.

| Command | Key | Description |
|---------|-----|-------------|
| Search | `Alt+S` | Filters the list as you type |
| Add | `Alt+A`, or `Ctrl+A` in the list | Opens the Add Shortcut dialog |
| Edit | `Alt+E`, or `F2` or `Enter` in the list | Edits the selected shortcut |
| Delete | `Alt+D`, or `Delete` in the list | Deletes the selected shortcut after you confirm |
| Import | `Alt+I` | Adds shortcuts from a JSON file |
| Export | `Alt+X` | Saves all shortcuts to a JSON file |
| Turn On or Off | `Alt+B` | Same as `NVDA+Alt+Shift+K` |
| Close | `Escape` or `Alt+C` | Closes the manager |

In the Add and Edit dialogs, `Alt+S` moves to the Shortcut field and `Alt+E` moves to the "Expands to" field. If you add a shortcut that already exists, you are asked to use Edit instead. The dialog stays open with what you typed, so you can choose another name.

## Advanced Features

### Import/Export

To back up or share your shortcuts:

1. Open the manager (`NVDA+Shift+K`)
2. Choose Export (`Alt+X`) to save your shortcuts to a JSON file
3. Choose Import (`Alt+I`) to load shortcuts from a JSON file. After you confirm, imported shortcuts are added to yours, and a shortcut with the same name is replaced by the imported one

### Special Characters

In the "Expands to" field:

- Type `\n` for a new line
- Type `\t` for a tab
- Spaces and line breaks at the start or end of the text are kept

### Creating Effective Shortcuts

**Best practices:**

- Keep shortcuts short and easy to remember
- Avoid real words, so you do not expand them by mistake
- Use consistent patterns, for example end all email shortcuts with @
- Group related shortcuts with the same beginning

**Examples:**

- Email signatures: `sig1`, `sig2`, `sigwork`
- Addresses: `addr1`, `addr2`
- Phone numbers: `ph1`, `ph2`
- Templates: `tpl1`, `tpl2`

## Live Hints

In standard Windows edit boxes, such as those in many dialogs and in WordPad, NVDA says "Press NVDA+E to expand to:" followed by the full text when the text at the cursor is a shortcut. Long texts are shortened. Live hints are not available in web browsers or in the new Notepad of Windows 11, but `NVDA+E` works there. NVDA's own windows, such as the dialogs of this add-on, give no hints.

## Troubleshooting

### Shortcut not expanding?

- Make sure expansion is on (`NVDA+Alt+Shift+K`)
- Make sure you are in an editable text field
- Make sure the shortcut is in the manager, with the same capital letters
- Do not type punctuation right after the shortcut
- For a shortcut with spaces, type the whole phrase
- Press `NVDA+Shift+S` to hear what the add-on finds at the cursor

### NVDA+E still behaves like an old version?

Version 1.1.1 was published under a different add-on name, so it can stay installed next to newer versions and take over their keys. Remove it when NVDA asks after it starts, or open the Add-on Store, go to the installed add-ons, and remove the copy of this add-on whose version is 1.1.1. Then restart NVDA.

### Undo not working?

- Press `NVDA+Shift+E` right after expanding, before you type or move the cursor
- Only the last expansion can be undone, and only once

### Manager dialog not opening?

- Make sure no other NVDA dialog is open
- Try restarting NVDA
- Check NVDA's log for errors

## Supported Applications

`NVDA+E` works in most Windows applications, including:

- Microsoft Office (Word, Outlook, Excel)
- Web browsers (Chrome, Firefox, Edge)
- Text editors (Notepad, Notepad++, VS Code)
- Email clients
- Social media applications
- Chat applications

## Privacy & Data

- All shortcuts are stored on your computer
- No data is sent to external servers
- Shortcuts file: `keyboardShortcutsPro.json` in your NVDA settings folder (`%APPDATA%\nvda` for installed copies, `userConfig` for portable copies)
- The add-on does nothing on secure screens, such as the Windows sign-in screen and UAC prompts

## Contributing

Found a bug or have a suggestion? Please visit:  
<https://github.com/Mohammedkhaled96/keyboard_shortcut_autocomplete_pro>

## Changelog

### Version 1.1.4 (2026)
- Compatible with NVDA 2026.1 and later; last tested NVDA version is now 2026.3.3. NVDA 2026.1 changed its add-on API, so older builds of this add-on are disabled there
- Fixed "Failed to expand shortcut" when the clipboard holds no text (Windows error 1168). Thanks to the user who reported this and sent a fix
- Fixed expansion in browser edit boxes: the whole shortcut is now selected with NVDA's text functions and checked before it is replaced, so expanding right after typing works and no characters are left behind when the cursor is inside the shortcut
- Controls that do not report text around the cursor, or cannot select text, still use the previous Backspace method when it is safe
- Undo now checks that the last expansion is right before the cursor, then selects and replaces it the same way as expansion
- Shortcuts that contain spaces now expand, such as the default "السلام عليكم" and "اللهم صل", with the cursor in any of their words
- The previous clipboard text is put back only after the paste has finished, and not at all if you copied something else in the meantime
- The shortcuts manager has a single Close button, because changes are saved immediately
- A shortcuts file that cannot be read is kept as keyboardShortcutsPro.json.bak instead of being overwritten
- Importing shortcuts keeps the manager's search filter
- In the shortcuts manager, the on/off button now uses Alt+B. It used to share Alt+D with Delete and Alt+E with Edit, so those keys did not press the button
- Fixed expansion while the keyboard is set to Arabic, or to another language without Latin letters: the shortcut was selected but not replaced
- Closing the shortcuts list or the shortcuts manager now takes you back to the window you were in. Before, focus could land on the Windows desktop, and the shortcut you chose in the list was not spoken
- Live hints are no longer spoken in NVDA's own windows, such as the Add Shortcut and Edit Shortcut dialogs, where they were misleading
- Editing a shortcut always shows its full text. Long texts were sometimes cut short before
- Spaces and line breaks at the start or end of a shortcut's text are kept
- If you add a shortcut that already exists, the dialog stays open with what you typed
- After you add, edit or delete a shortcut, the manager's list stays at that shortcut instead of jumping to the top
- The manager's status changes at once when you press NVDA+Alt+Shift+K while it is open
- Expanding and undoing are faster. NVDA no longer pauses for a fixed time, and waits only when a program, such as a browser, takes a moment to select the text
- Fixed an error written to NVDA's log when Windows shows a secure screen, such as a UAC prompt
- For developers: the code is split into smaller files, automatic tests and checks run on every change, the version is kept only in manifest.ini, and the help page is built from readme.md
- The add-on is disabled on secure screens (Windows sign-in and UAC)
- If version 1.1.1, which was published under a misspelled add-on name, is still installed, you are offered to remove it. It uses the same keys and kept newer versions from loading
- Shortcuts are saved in the settings folder of the NVDA copy in use, so portable copies keep their own shortcuts; existing shortcuts are copied over automatically
- Commands now have their own "Keyboard Shortcut Autocomplete Pro" category in NVDA's Input Gestures dialog
- Updated for current NVDA: new message dialogs on NVDA 2025.1 and later, no deprecated dialog functions, and safer saving of the shortcuts file

### Version 1.1.3 (2026)
- More reliable word detection in complex UIs: falls back to the focused control's value when caret text is unavailable ([#1](https://github.com/Mohammedkhaled96/keyboard_shortcut_autocomplete_pro/pull/1), thanks @Umit-Ulusoy)
- Simplified expansion path that always uses the robust clipboard-based strategy
- New Turkish default shortcuts (`sa`, `as`, `kg`, `hg`, `hb`, `ao`, `kib`, `tşk`)
- Quieter logging when word detection fails
- Packaged builds are now published on GitHub Releases

### Version 1.1.1 (2025)
- Complete rewrite with professional interface
- Added search functionality in manager
- Import/Export capabilities
- Live expansion hints
- Undo functionality
- Thread-safe operations
- Enhanced error handling
- Improved text expansion reliability

### Version 1.0.0 (2024)
- Initial release
- Basic text expansion
- Simple shortcuts manager

## Acknowledgments

Special thanks to the NVDA community for their continuous support and feedback.

## License

This addon is licensed under GNU General Public License v2.  
For full license text, visit: <https://www.gnu.org/licenses/gpl-2.0.html>

---

For support, feature requests, or bug reports, please contact:  
<mohammed.khaled.mahmoud1996@gmail.com>