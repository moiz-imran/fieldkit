---
name: spec-writing
description: Write or rewrite a spec, brief, acceptance criteria, decision record, ticket text, prompt or tool description in controlled technical English (after ASD-STE100), so that an agent or a non-native reader cannot misread it. Use when writing text another agent will act on, when the user says "spec-writing", "STE", "simplified technical english" or "make this unambiguous", or when text reads as dense, hedged or easy to misparse. Not for marketing or creative copy. For the spec process itself (what sections a spec needs), use spec-driven-development.
---

# Spec writing (controlled technical English)

ASD-STE100 is the aerospace standard that stops maintenance technicians from misreading manuals. It removes the two main causes of misreading: words with more than one meaning, and sentences with more than one possible structure. An agent that reads a brief is in the same position as the technician: it acts on the text and cannot ask the author.

This skill applies the STE rules that you can check from the text alone. It does not have the official STE dictionary. Never call a text "STE-compliant".

## Modes

Pick the mode from the text type. Do not announce it.

- **Strict**: briefs, specs, acceptance criteria, `decisions.md` entries, review findings, prompts, tool descriptions, error messages. Apply every rule.
- **Light**: PR descriptions, READMEs, changelogs, explanations for people. Apply the sentence and structure rules. Treat the word rules as advice, because prose needs some range.

## Rules

### Sentences

1. One instruction per sentence. Two actions share a sentence only when they happen at the same time.
2. Length: 20 words maximum for an instruction, 25 for a description. Exceed it only to keep a condition, a number or a scope qualifier, and then flag it (see Output).
3. Active voice. Use the passive only when the actor is unknown or does not matter.
4. Put the condition before the instruction: "If the test fails, read the log."
5. Use the imperative for instructions: "Run the migration."
6. No semicolons. Write two sentences.
7. Use a numbered list for steps in sequence and a bulleted list for three or more conditions or items.
8. Keep the subject, the verb and the articles. "Files not backed up are lost" does not say which files.
9. Paragraphs: one topic, six sentences maximum, topic sentence first.
10. A warning starts with the command or the condition, then gives the reason. Put it before the step it applies to.

### Words

11. One thing, one name. Do not rotate synonyms ("user", "customer", "client") for one thing. If two names are in the source for one thing, pick one.
12. One action, one verb. Do not mix "check", "verify" and "confirm" for one action.
13. Use the verb, not a noun form of it: "Analyze the log", not "Perform an analysis of the log".
14. No phrasal verbs: "start", not "spin up" or "kick off". "Contact", not "reach out to".
15. Noun clusters: three words maximum. Break a longer one with a preposition: "the inlet valve of the fuel pump".
16. Plain words: "use" not "utilize", "start" not "initiate", "before" not "prior to", "make sure" not "ensure".
17. No marketing words: seamless, robust, powerful, blazing-fast. Delete them, or give the measurement.
18. Define a domain term once, in a short glossary at the top, when a reader outside the team can misread it.

### Requirements words

19. In a spec or a brief, use "must" for an obligation, "must not" for a prohibition and "can" for a permission. Do not use "should" for a requirement. A reader can treat "should" as optional.

### Tense

20. Use simple tenses: "The job failed", not "The job has failed". Keep a compound form when it carries information that the simple form loses, for example current state ("the job has completed and its output is ready") or a hedge ("may have failed").

## Meaning comes first

These rules win over every rule above.

- **Keep modality.** A hedge is content. "May have failed" stays "may have failed". "Could be caused by X" never becomes "X is the cause". A length limit often tempts you to cut the hedge. Do not.
- **Add no facts.** A rewrite does not supply a cause, a frequency, a mechanism or a new step. If a new sentence makes the text useful (for example, what to do about a warning), mark it as added.
- **Keep every condition, scope qualifier, number and exception.** Keep the longer sentence before you drop one.
- **Stop at unambiguous, not at shortest.** Over-compressed text costs the reader time.
- **Form does not fix substance.** If the text has nothing to say, say that. Do not polish it.

## Not in scope

Keep these exact: code, commands, file paths, identifiers, configuration values, quoted errors and logs, text the user says to keep, and text in another language.

## Process

1. Read the text once for meaning before you change it.
2. Scan it for these six habits. Each one is a specific word or mark that you can point at:
   - synonym rotation for one thing
   - stacked hedges with no claim ("it is important to note that this may potentially help")
   - noun forms of actions ("perform", "conduct", "carry out" + noun)
   - marketing adjectives
   - run-on sentences (semicolons, chains of em dashes)
   - phrasal verbs
3. Fix each sentence that breaks a rule. Before you commit to a fix, compare its modality and its facts with the source.
4. If the text already obeys the rules, say so. Do not change compliant text.

## Output

- **Writing new text**: give the text.
- **Rewriting**: give the rewritten text only. No preamble, no mode, no change summary. If you kept a longer phrase on purpose, add one line after the text: `Kept as-is: <phrase> (<the precision that a shorter form loses>)`. If you added a sentence, add `Added: <sentence>`.
- **When the user asks for the changes** ("show the diff", "which rules"): give a table instead.

  | Rule | Original | Rewrite |
  |---|---|---|
  | One instruction per sentence | "Open the file and read line 3, then check it." | "Open the file. Read line 3. Check the value." |

## Example

Before:

> Once the upstream job has completed and assuming no errors were raised, the downstream agent should proceed to consume the output artifact, though it is worth noting that partial artifacts are sometimes produced under timeout conditions.

After:

> Wait until the upstream job finishes with no errors. Then read the output artifact. Warning: a timeout sometimes produces a partial artifact. Make sure that the artifact is complete before you use it.
>
> Added: "Make sure that the artifact is complete before you use it."

"Sometimes" stays, because the source did not say "always". "Should proceed to consume" becomes a command, because the reader is the agent that acts.
