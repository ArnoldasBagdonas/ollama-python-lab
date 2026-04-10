# Git Commit Message Instruction

Review only the staged changes in the active Git repository.
Ignore unstaged and untracked files.

## Constraints
- Do **not** commit any changes.
- Base all commit message suggestions on the **staged changes** and their context.
- Generate **3 to 5** alternative commit messages.
- Also generate **2 to 4 WIP commit messages** so the user can choose a temporary checkpoint message when the work is not finished.

## Format
Use **Conventional Commits**:

```text
<type>: <message>
```

## Allowed Types

Use these types, in this preferred order for this repository:

1. feat — introduced a new feature
2. fix — patched a bug
3. docs — documentation-only changes
4. style — formatting or whitespace changes with no semantic impact
5. refactor — code changes that neither fixed a bug nor added a feature
6. perf — performance improvements
7. test — added or corrected tests
8. chore — build, tooling, maintenance, or auxiliary changes

## Message Rules

- Write the message in past tense.
- Keep the message concise, with a maximum of 12 words.
- Describe what was done, not what should be done.
- Summarize the actual result of the staged changes.
- Avoid imperative verbs such as add, remove, update, or switch.
- Prefer concrete wording over vague summaries.
- Match the type to the dominant impact of the staged changes.

## WIP Rules

When generating WIP options:

-  Still use Conventional Commits format.
-  Prefix the message body with WIP after the type.
- WIP messages should still reflect the actual current state of the staged changes.
- Do not use placeholder text such as misc changes or work in progress alone.

Example:

```text
refactor: WIP reorganized validation flow
```

## Output Requirements

Return:

- 3 to 5 final commit message options
- 2 to 4 WIP commit message options