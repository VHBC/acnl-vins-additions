# Save file I/O: the game's read / write helpers and the commit (2026-11-26)

Found while fixing save safety (bug hunt 2026-11-25, A04-3 / A07-4). See also title_persist.md (the save task's
steps) and town_layer1_storage.md (the write choke point FUN_005ca688).

## FUN_001b8b74(path, offset, buf, size): read part of a file of the save archive
- Opens the archive (FUN_001b85c0; 0 -> returns 8), opens the file, seeks, reads, closes.
- Returns **1** on success. **A short read also returns 1** (the count is compared, but when the close succeeds the
  function still falls through to "return 1"): callers must check the data (magic, version) themselves.
- Errors go through FUN_001b8a08(result), which maps an FS result to a small code (description = result & 0x3ff,
  module bits & 0x3fc00 == 0x4400 = FS):
  | FS description | returns | meaning |
  |---|---|---|
  | (no error bit) | 1 | ok |
  | 100..179 | **5** | not found (FileNotFound 112, PathNotFound 113, NotFound 120, ArchiveNotMounted 101) |
  | 180..199 | 8 | already exists |
  | 200..219 | 4 | out of space (InsufficientSpace 210) |
  | DAT_001b8b6c..399 | 3 | |
  | 230..339 | 8 (some log through FUN_0012f598) | |
  | anything else | 8 | |
- So for the mod's own vins_*.dat files: **5 = no file yet**; any other code but 1 = the file is there but could
  not be read, and must not be overwritten with an empty state.

## FUN_001b8e44(path, offset, buf, size, flag): write part of a file (the mod's save_write)
- Creates the file if needed, writes, closes. The mod's .dat files are written with it from the commit hook.

## The commit
- The save task FUN_001d3720 writes the save's sections (step 7, FUN_0070e76c / FUN_001b96d0 = the whole 0x89B00 of
  garden_plus.dat from the staging copy) and then, for flags & 0x401f800 and not 0x8000000, commits with
  FUN_001b9400 = fs ControlArchive on the save archive. Other tasks write sections without a commit.
- The save's format file (save.metadata) says duplicate_data = 1: on a 3DS nothing written is kept until that commit.
  The recomp's own storage now matches this in spirit: files are written whole at commit / flush / close / stop.
