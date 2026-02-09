## Documentation Ingestion

### Supported Formats

* `.md`
* `.txt`
* `.html`

### Requirements

* Preserve file path
* Preserve section headers
* Attach metadata:

  ```
  source_type=doc
  file_path
  ```

---

## GitHub Ingestion

### Behavior

* Clone repo via HTTPS
* Read files recursively

### Ignore

* .git
* node_modules
* .venv
* dist
* build

### Allowed Files

* .py
* .js
* .ts
* .md

### Metadata

```
source_type=repo
repo_name
file_path
language
```

---
