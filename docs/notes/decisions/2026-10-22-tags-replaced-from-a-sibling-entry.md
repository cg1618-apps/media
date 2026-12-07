# Genres and labels are replaced from a series or franchise entry

**Replace genres & labels from…** (`forms/TagReplace.jsx`) is offered wherever
a media entry carries classification tags, with **Compare with…** beside it.

- **Replaced, not appended.** Picking a source overwrites each field with the
  source's value, clearing one the source has empty. The use is "tag this like
  that one", and a merge left old tags behind to remove by hand. Nothing is
  saved until the form is, and the wording says "Replace".
- **Series first, then the franchise**, split in the browser from the one
  franchise list, so there is no new endpoint.
- **Same media type only**: tags are scoped per type, so another type's values
  would not be offered by this form's pickers.
- **Compared, beside replaced.** "Compare with…" shows the same media
  entries' tags against the form's without touching them, for the case where
  the answer is "some of that one's tags": the owner reads the difference and
  picks by hand, rather than replacing and then removing.
- **Read at the pick.** The source is read afresh when it is picked rather
  than taken from the list the form loaded, because Modify switches media
  entry in place: a sibling saved on the same page would otherwise be copied
  as it was before its save.
- **Genres and labels only.** A game's theme, mode, combat mode and platform
  describe its play rather than its kind, and are left out.
