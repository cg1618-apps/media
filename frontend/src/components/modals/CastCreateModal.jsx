// Frontend: asks how a save creates the new characters its cast names.
//
// The cast editor creates nothing before the save: a character typed or
// imported from MAL only marks its row new (lib/castSave.js). A save whose
// cast holds one asks here first (hooks/useCastCreate.jsx). Quick create
// takes each character as its row holds it, the cast row's remark carried
// over; Fill in details shows one form per character - gender, remark and
// its four names - stepping through them with Back and Next, and "Quick
// create the rest" finishes from any step with the rest as they stand.
// Identities and seiyuu are created by the save without asking.
import { useState } from "react";

import { GenderField } from "../forms/EntityProfileFields";
import { Field, inputCls } from "../forms/FormField";
import { Button, Eyebrow, sectionTitleCls } from "../ui/primitives";
import { quickCreateCharacter } from "../../lib/castSave";

const NAME_FIELDS = [
  ["en", "EN"],
  ["cn", "CN"],
  ["jp", "JP"],
  ["alt", "Alt"],
];

function nameOf(character) {
  const shown = character[`name_${character.display_name_field}`];
  return (
    shown ||
    NAME_FIELDS.map(([key]) => character[`name_${key}`]).find(Boolean) ||
    ""
  );
}

// The form a character starts from: what Quick create would send.
function formOf(character) {
  const quick = quickCreateCharacter(character);
  return {
    gender: quick.gender || "",
    remark: quick.remark || "",
    name_en: quick.name_en || "",
    name_cn: quick.name_cn || "",
    name_jp: quick.name_jp || "",
    name_alt: quick.name_alt || "",
  };
}

const hasName = (form) => NAME_FIELDS.some(([key]) => form[`name_${key}`].trim());

// The new_character a form makes: the row's (key, MAL id and link, photo)
// with the form's fields over it. The display name stays on the field the row
// chose while that name is filled, and otherwise moves to the first filled one.
function characterFrom(character, form) {
  const next = { ...character.newCharacter };
  for (const [key] of NAME_FIELDS) next[`name_${key}`] = form[`name_${key}`].trim() || null;
  next.gender = form.gender || null;
  next.remark = form.remark.trim() || null;
  if (!next[`name_${next.display_name_field}`]) {
    next.display_name_field = NAME_FIELDS.map(([key]) => key).find((key) => next[`name_${key}`]);
  }
  return next;
}

function CharacterForm({ form, onChange }) {
  const update = (key, value) => onChange({ ...form, [key]: value });
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {NAME_FIELDS.map(([key, label]) => (
          <Field key={key} label={`Name ${label}`}>
            <input
              aria-label={`Character name ${label}`}
              className={inputCls}
              value={form[`name_${key}`]}
              onChange={(e) => update(`name_${key}`, e.target.value)}
            />
          </Field>
        ))}
      </div>
      <GenderField form={form} update={update} />
      <Field label="Remark">
        <input
          aria-label="Character remark"
          className={inputCls}
          value={form.remark}
          onChange={(e) => update("remark", e.target.value)}
        />
      </Field>
    </div>
  );
}

/**
 * `characters` - the cast's new characters, `[{ key, newCharacter, remark }]`
 *   (lib/castSave.js newCastCharacters): `remark` is the first cast row's.
 * `onConfirm(newCharacters)` - one new_character per entry of `characters`,
 *   in order.
 * `onCancel()` - nothing is created.
 */
export default function CastCreateModal({ characters, onConfirm, onCancel }) {
  // null is the first choice; a number is the Fill in details step shown.
  const [step, setStep] = useState(null);
  const [forms, setForms] = useState(() => characters.map(formOf));
  const total = characters.length;
  const many = total === 1 ? "character" : "characters";

  const finish = () => onConfirm(characters.map((c, k) => characterFrom(c, forms[k])));
  const quickCreate = () => onConfirm(characters.map(quickCreateCharacter));
  const current = step === null ? null : forms[step];
  const named = current ? hasName(current) : true;
  const last = step === total - 1;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`Create new ${many}`}
        className="bg-surface border border-border shadow-xl max-w-lg w-full mx-4 max-h-[90vh] flex flex-col overflow-hidden"
      >
        <div className="px-6 py-3 border-b border-border flex items-center justify-between gap-3">
          <h3 className={sectionTitleCls}>Create new {many}</h3>
          {step !== null && (
            <span className="font-mono text-[11px] text-text-muted">
              {step + 1} of {total}
            </span>
          )}
        </div>
        <div className="px-6 py-5 space-y-4 overflow-y-auto">
          {step === null ? (
            <section className="space-y-2">
              <Eyebrow as="h4">
                {total} new {many}
              </Eyebrow>
              <ul className="text-sm text-text space-y-0.5">
                {characters.map((c) => (
                  <li key={c.key}>{nameOf(c.newCharacter)}</li>
                ))}
              </ul>
            </section>
          ) : (
            <section className="space-y-3">
              <Eyebrow as="h4">{nameOf(characters[step].newCharacter)}</Eyebrow>
              <CharacterForm
                form={current}
                onChange={(form) => setForms((prev) => prev.map((f, k) => (k === step ? form : f)))}
              />
              {!named && (
                <p className="text-sm text-danger">Give the new character at least one name.</p>
              )}
            </section>
          )}
        </div>
        <div className="px-6 py-3 border-t border-border flex flex-wrap gap-2 justify-end">
          <Button onClick={onCancel}>Cancel</Button>
          {step === null ? (
            <>
              <Button onClick={() => setStep(0)}>Fill in details</Button>
              <Button kind="primary" onClick={quickCreate}>
                Quick create
              </Button>
            </>
          ) : (
            <>
              <Button onClick={() => setStep(step === 0 ? null : step - 1)}>Back</Button>
              {!last && (
                <Button disabled={!named} onClick={finish}>
                  Quick create the rest
                </Button>
              )}
              <Button
                kind="primary"
                disabled={!named}
                onClick={() => (last ? finish() : setStep(step + 1))}
              >
                {last ? "Create and proceed" : "Next"}
              </Button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
