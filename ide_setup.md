# Fixing Python Import Errors in VS Code

If you see "Could not find import..." errors but your application runs fine, it means your editor is not using the same Python environment as your terminal.

1.  **Open VS Code Command Palette**:
    - Press `Ctrl+Shift+P` (Windows/Linux) or `Cmd+Shift+P` (Mac).

2.  **Select Interpreter**:
    - Type `Python: Select Interpreter` and press Enter.

3.  **Choose the Virtual Environment**:
    - Look for an entry that says `('venv': venv)` or points to `.\venv\Scripts\python.exe`.
    - It should be marked as "Recommended" or simply be in the list.

4.  **Reload Window**:
    - Press `Ctrl+Shift+P` again and type `Developer: Reload Window`.
    - This refreshes the editor and should remove the red squiggles.

## Still seeing errors?
If `venv` is not listed:
1.  Click "Enter interpreter path...".
2.  Click "Find...".
3.  Navigate to your project folder -> `venv` -> `Scripts` -> `python.exe`.
