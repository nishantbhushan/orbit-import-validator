# User Guide

## Run From Project Root

Open PowerShell in:

```powershell
C:\Users\NishantBhush_66f9h0\OneDrive - Orbit Analytics, Inc\Documents\projects\import_job_analysis
```

## Install Dependencies

If needed:

```powershell
python -m pip install -r requirements.txt
```

## Main Commands

Show top-level help:

```powershell
python .\run_import_prep.py help
```

Run validation with prompts:

```powershell
python .\run_import_prep.py
```

Run validation with a direct `.orb` path:

```powershell
python .\run_import_prep.py C:\path\to\file.orb
```

Run validation and force artifact type:

```powershell
python .\run_import_prep.py C:\path\to\file.orb --artifact-type report
python .\run_import_prep.py C:\path\to\file.orb --artifact-type domain
```

Run domain validation in replace mode:

```powershell
python .\run_import_prep.py C:\path\to\domain.orb --replace-domain
```

## Prompts You Will See

The validator asks for:

- `.orb` file path
- Oracle hostname
- Oracle port
- service name or SID
- Oracle username
- Oracle password
- schema containing `orb_meta_object`
- Oracle Client library directory, if thick mode is needed

## Status Output

During validation, the program shows stage progress like:

```text
[1/5] Reading .orb archive and XML payload (15 ms)
[2/5] Determining artifact type (0 ms)
[3/5] Extracting object keys and XML hierarchy (24 ms)
[4/5] Querying Oracle for existing objects and hierarchy (2 s)
[5/5] Evaluating import checks (3 ms)
```

## Validation Rules

### Report `.orb`

A report is inferred when the XML root is `Report` or `report`.

The validator checks that report dependencies already exist in the database. It checks:

- `inheritedMetaObjectKey`
- `category/objectKey`
- `logicalColumn/objectKey`
- equivalent dependency references under parameters and conditions

It does not treat report-created objects like `rcol/objectKey` as dependencies.

### Domain `.orb`

A domain is inferred when the XML root is `domain`.

The validator checks whether imported objects already exist in the database.

If `--replace-domain` is used, objects under the same root domain are allowed and are not treated as conflicts.

## Results

If validation passes:

```text
All checks passed. The file is OK to import.
```

If validation fails:

```text
Import check failed. The file is not OK to import.
```

The output then shows:

- missing dependencies
- conflicting existing objects
- XML hierarchy
- database hierarchy
- issue messages

## Oracle Thick Mode

If you see an error like `DPY-3015`, the database account requires Oracle thick mode.

Install Oracle Instant Client and provide the folder path containing the Oracle client libraries when prompted.
