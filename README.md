# Orbit Import Prep

Framework for validating Orbit `.orb` import artifacts before import.

## Goal

The project is designed around two validation modes:

1. `report` import:
   - parse a zipped `.orb` file
   - extract object keys from the XML payload
   - verify that all dependent objects already exist in the target database

2. `domain` import:
   - parse a zipped `.orb` file
   - extract object keys from the XML payload
   - verify whether any objects already exist in the target database

## Design choice: direct SQL over pandas

For the main validation path, use direct Oracle queries.

Why:

- existence checks are set-based database operations
- Oracle can optimize joins, filters, and batching better than loading full datasets into memory
- `.orb` validation is mostly lookup logic, not dataframe-heavy analytics

Use pandas later only if you want:

- analyst-friendly exports
- reconciliation reports
- ad hoc comparison workflows

## Project layout

```text
src/orbit_import_prep/
  cli.py
  models.py
  services/
    orb_reader.py
    object_key_extractor.py
    validator.py
  repositories/
    base.py
    oracle.py
tests/
```

## Quick start

1. Install:

```powershell
pip install -e .
```

2. Run:

```powershell
python .\run_import_prep.py
```

For command examples and usage details, see [USER_GUIDE.md](C:/Users/NishantBhush_66f9h0/OneDrive%20-%20Orbit%20Analytics,%20Inc/Documents/projects/import_job_analysis/USER_GUIDE.md:1).

3. The program will prompt for:

- `.orb` file path
- Oracle hostname
- Oracle port
- service name or SID
- database user
- database password
- schema name

## Current state

This is an initial framework. The extractor now understands the basic Orbit XML tree structure:

- root tag determines artifact type (`domain` or `report`)
- any node containing both `objType` and `objectKey` is treated as an Orbit object
- the matching description is taken from `properties/description/localeStringMap/en`, with `name` as fallback

The Oracle lookup is based on `SCHEMA.orb_meta_object.obj_key`.
