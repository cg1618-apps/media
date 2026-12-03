# Image files are kept while anything names them

One stored image file can be named by several records at once: a merge moves
a loser's download onto the survivor, an upload is attached to several
owners, a cast photo copies a portrait's key, and a Pull brings in columns
that name another record's download. Deleting a record used to delete "its"
file by name, which removed the picture from every other record naming it,
and a re-download wrote over a file another record showed.

So every path that deletes a file asks one question first,
`image_usage.file_in_use(db, key, ignoring=owners)`, and a download asks it
before choosing a name.

## Why one helper reads every column

The users of a file are spread over ten columns, the attachment table and
two spellings of the same key. A check per call site would each read a
different subset, and the orphan sweep already showed what a forgotten table
costs: every file of that table reported as orphaned and deleted.
`FILE_COLUMNS` is the single list; a new image column is added there.

## Why a shared download gets a new name instead of being skipped

Rejected: skip the download when the canonical file is shared. The owner then
keeps showing another record's picture with no way to get its own. Rejected:
copy the current file to the other users and overwrite. That rewrites other
records' columns as a side effect of filling this one. Writing
`<owner_type>/<id>-<suffix>.jpg` and pointing only this owner at it changes
nothing else, and `is_own_download` recognises the suffixed name, so the
re-download and delete rules treat it as the owner's own file.

## Why the check runs before the commit and the deletion after it

The check reads the database as it will be once the delete lands, with the
owners being deleted passed as `ignoring`. Deleting the file only after the
commit means a rolled-back delete never loses a file a surviving row still
names.

## Why cast rows got a foreign key instead of a delete call

Every path that deletes a media entry (Delete, Clean Orphans, and any added
later) would have needed its own call to remove cast rows. A composite
`(entry_id, media_type)` foreign key onto `media` with `ON DELETE CASCADE`
holds for every path, as `media_relation` already does.
