// Frontend: a cast as the save sends it.
//
// The cast editor creates nothing before the save. A character, identity or
// seiyuu typed or imported and not in the database yet is only marked on its
// row - `new_character` (rows sharing its `key` share the one character),
// `new_identity`, a voice's `new_person` - and the save that carries the cast
// (PUT /api/casting/..., or a media entry's Add / Modify body key `cast`)
// creates them, all in one commit. castSavePayload is that body's `cast`;
// newCastCharacters is what the save asks about first (hooks/useCastCreate).

// The new character a row holds, or null: only a row with no character_id.
function newCharacterOf(row) {
  return !row?.character_id && row?.new_character ? row.new_character : null;
}

function voicePayload(voice) {
  const remark = voice.remark || null;
  if (voice.person_id) return { person_id: voice.person_id, remark };
  if (voice.new_person) return { new_person: voice.new_person, remark };
  return null;
}

// One row as the API takes it: what the row names and its casting fields,
// nothing the editor holds for show (names, the resolved and fallback
// photos, the identity_row marker). A role of "" is no role; a credited name
// is trimmed, blank being none.
function rowPayload(row) {
  const out = { character_id: row.character_id || null };
  const newCharacter = newCharacterOf(row);
  if (newCharacter) out.new_character = newCharacter;
  out.identity_id = row.identity_id || null;
  if (!row.identity_id && row.new_identity) out.new_identity = row.new_identity;
  return {
    ...out,
    voices: (row.voices || []).filter(Boolean).map(voicePayload).filter(Boolean),
    role: row.role || null,
    position: row.position ?? null,
    photo_file: row.photo_file || null,
    photo_focus: row.photo_focus || null,
    credited_name: (row.credited_name || "").trim() || null,
    remark: row.remark ?? null,
  };
}

/**
 * The cast rows a save sends. A row naming no character (the editor's blank
 * row) is dropped, as is a voice naming no person - a seiyuu line nobody
 * filled in.
 */
export function castSavePayload(cast) {
  return (cast || [])
    .filter((row) => row && (row.character_id || row.new_character))
    .map(rowPayload);
}

/**
 * The distinct new characters of a cast, in cast order, by `key`:
 * `[{ key, newCharacter, remark, rows }]` - the first row's `new_character`,
 * that row's remark, and the index of every row sharing the key. A new
 * character with no key is its row's alone.
 */
export function newCastCharacters(cast) {
  const byKey = new Map();
  (cast || []).forEach((row, index) => {
    const newCharacter = newCharacterOf(row);
    if (!newCharacter) return;
    const key = newCharacter.key ?? `row:${index}`;
    const held = byKey.get(key);
    if (held) {
      held.rows.push(index);
      return;
    }
    byKey.set(key, {
      key,
      newCharacter,
      remark: (row.remark || "").trim() || null,
      rows: [index],
    });
  });
  return [...byKey.values()];
}

/**
 * Quick create: the new character as its row holds it, the cast row's remark
 * carried over when the character has none of its own.
 */
export function quickCreateCharacter({ newCharacter, remark }) {
  return newCharacter.remark || !remark ? newCharacter : { ...newCharacter, remark };
}

/**
 * The cast with each new character replaced by its answer: `answers[k]` is
 * the new_character of `characters[k]` (newCastCharacters), written into
 * every row sharing its key.
 */
export function withNewCharacters(cast, characters, answers) {
  const byRow = new Map();
  characters.forEach((character, k) => {
    character.rows.forEach((index) => byRow.set(index, answers[k]));
  });
  return (cast || []).map((row, index) =>
    byRow.has(index) ? { ...row, new_character: byRow.get(index) } : row,
  );
}
