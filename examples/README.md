# Example

`discharge_letter.txt` is an invented hospital discharge summary. With a local model running in Ollama:

```bash
medibridge examples/discharge_letter.txt --lang "Roman Urdu" --level simple --out out/
```

Expected: a plain-language explanation of the diagnosis, each medicine and its timing, the follow-up dates, and
the warning signs, with every number checked against the letter. It explains; it does not give medical advice.
