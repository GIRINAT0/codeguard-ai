# CodeGuard AI Engineering & Security Knowledge Base

## Rule 1: Avoid Dynamic Code Execution (eval / exec)
Using `eval()` or `exec()` in Python or JavaScript allows attackers to inject arbitrary code if any input is user-controlled. Replace `eval()` with `ast.literal_eval()` in Python or `JSON.parse()` in JavaScript.

## Rule 2: Prevent SQL Injection
Never build SQL queries using string concatenation (`+`), `%` formatting, or f-strings. Always use parameterized queries (`cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))` in Python or `PreparedStatement` in Java).

## Rule 3: Prevent OS Command Injection
Avoid `subprocess.run(..., shell=True)` in Python and `Runtime.getRuntime().exec()` in Java. Pass command arguments as an explicit list with `shell=False` or `ProcessBuilder`.

## Rule 4: Prevent Cross-Site Scripting (DOM XSS)
In JavaScript, assigning untrusted strings to `.innerHTML` or calling `document.write()` allows script injection. Use `.textContent` for plain text or sanitize markup with DOMPurify.

## Rule 5: Avoid Insecure Deserialization
Do not call `pickle.loads()` on untrusted network or user payloads because pickle can execute arbitrary Python objects during decoding. Use JSON with schema validation instead.

## Rule 6: Keep Cyclomatic Complexity Low
Functions with cyclomatic complexity >= 8 are difficult to unit test and prone to edge-case bugs. Refactor nested `if/else` blocks using early returns and small single-purpose helper functions.

## Rule 7: Eliminate Unused Variables and Duplicate Code
Unused variables and duplicated statements increase maintenance cost and hide logic errors. Remove dead variables, use strict equality (`===`) in JavaScript, and extract repeated blocks into shared helpers.

## Rule 8: Explicit Exception Handling
Avoid bare `except:` clauses in Python or empty `catch (Exception e) {}` blocks in Java. Catch specific exceptions and log or handle failures explicitly.
