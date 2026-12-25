// Frontend: the memes section. A meme is an ordered list of text lines plus at
// most one image; a line carrying a quote_id is also a Quote. Memes live in
// their own table, so this section talks to /api/meme rather than to /api/notes
// - which is why the notes registry marks it as an `external` shape.
//
// It moved out of NotesTemplate when that component became registry-driven;
// the franchise and collection pages mount it directly.
//
// `GroupMemeRows` is the same read view for rows this section does not own:
// an entry's series' and franchise's memes, which the notes provider fetches
// and hands to GroupNotes like any other section's group rows.
import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import MemeForm, {
  emptyMeme,
  toMemePayload,
} from "../../../components/forms/MemeForm";
import { attachUploadedImage } from "../../../components/forms/ImagePicker";
import { endpoints } from "../../../api/endpoints";
import { fetchJson, jsonBody } from "../../../api/client";
import { getQuoteImageUrl } from "../../../lib/covers";
import { useToast } from "../../../hooks/useToast";
import {
  ItemActions,
  LinkPill,
  SaveCancel,
  SectionCard,
  ShowAllToggle,
  brandTagCls,
  DraftPopup,
  EmptyHint,
  rowCls,
  useEntryCap,
} from "./ui";
import FavoriteStar from "../../../components/ui/FavoriteStar";
import LazyImage from "../../../components/ui/LazyImage";

// One meme as it reads: its image, its text, its episode, favourite and
// remark, and its link. `readOnly` draws the favourite as a mark rather than a
// toggle, for a row the page cannot write.
function MemeView({ item, readOnly = false }) {
  const imageUrl = getQuoteImageUrl(item.image_file);
  return (
    <div className="flex-1 space-y-1">
      {imageUrl && (
        <LazyImage
          src={imageUrl}
          alt=""
          className="mb-1 max-h-40 border border-border"
          onError={(e) => {
            e.currentTarget.style.display = "none";
          }}
        />
      )}
      {item.text && (
        <p className="text-sm text-text whitespace-pre-wrap">
          {item.text}
          {item.quote_id && <span className={`${brandTagCls} ml-1.5`}>quote</span>}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-[10px] text-text-faint">
        {item.episode && <span>{item.episode}</span>}
        {/* The viewer's own favourite - only with the feature. */}
        <FavoriteStar kind="meme" item={item} readOnly={readOnly} className="px-0.5" />
        {item.remark && <span>{item.remark}</span>}
      </div>
      {item.link && <LinkPill url={item.link} />}
    </div>
  );
}

// Another owner's memes, read-only: no Edit, Delete or favourite toggle, and
// folded past the same cap as the section's own rows. `notes` is the name
// GroupNotes passes a section's group rows under; here they are memes.
export function GroupMemeRows({ notes }) {
  const cap = useEntryCap(notes);
  return (
    <>
      {cap.visible.map((item) => (
        <div key={item.system_id} className={rowCls}>
          <MemeView item={item} readOnly />
        </div>
      ))}
      <ShowAllToggle {...cap.toggle} />
    </>
  );
}

export default function MemeSection({
  label,
  ownerType,
  ownerId,
  canWrite,
  onCount,
}) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const queryKey = ["memes-by-owner", ownerType, ownerId];

  const { data: items = [], isLoading } = useQuery({
    queryKey,
    queryFn: () => fetchJson(endpoints.memes.byOwner(ownerType, ownerId)),
    enabled: !!ownerType && !!ownerId,
    staleTime: 30_000,
  });

  // This section owns its rows, so the page cannot count them from the notes
  // it fetched. Reporting the count up is what lets the enclosing group card
  // know whether it is empty, and null says "still loading" so the group stays
  // open rather than collapsing on a count it does not have yet.
  useEffect(() => {
    onCount?.(isLoading ? null : items.length);
  }, [onCount, isLoading, items.length]);

  const [adding, setAdding] = useState(false);
  const [draft, setDraft] = useState(emptyMeme());
  const [editId, setEditId] = useState(null);
  const [editVal, setEditVal] = useState(emptyMeme());
  const cap = useEntryCap(items, {
    keep: (row) => row.system_id === editId,
  });
  const [busy, setBusy] = useState(false);

  // Creating a meme can create quotes too, so both caches are invalidated.
  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey });
    queryClient.invalidateQueries({ queryKey: ["memes-grouped"] });
    queryClient.invalidateQueries({ queryKey: ["quotes-by-entry", ownerType, ownerId] });
    queryClient.invalidateQueries({ queryKey: ["quotes-grouped"] });
  };

  // Runs one write and toasts a refusal; each write toasts its own success.
  const run = async (work) => {
    setBusy(true);
    try {
      await work();
    } catch (err) {
      showToast("error", err.message || "Save failed.");
    } finally {
      setBusy(false);
    }
  };

  const commit = async () => {
    if (!draft.text?.trim() && !draft.image_file?.trim()) return;
    await run(async () => {
      const created = await fetchJson(endpoints.memes.create(), {
        method: "POST",
        ...jsonBody(
          toMemePayload(draft, {
            owner_type: ownerType,
            owner_id: ownerId,
            sort_index: (items.length || 0) + 1,
          }),
        ),
      });
      let attached = true;
      // The meme had no id yet when the image was picked, so ImagePicker
      // could not attach it there - do it now that the row exists.
      if (draft.pending_image_id) {
        try {
          await attachUploadedImage(
            draft.pending_image_id,
            "meme",
            created.system_id,
            "cover",
          );
        } catch (err) {
          attached = false;
          showToast(
            "error",
            err.message || "Meme saved, but attaching the image failed.",
          );
        }
      }
      if (attached) showToast("success", "Added");
      setDraft(emptyMeme());
      setAdding(false);
      await refresh();
    });
  };

  const saveEdit = async () => {
    await run(async () => {
      await fetchJson(endpoints.memes.patch(editId), {
        method: "PATCH",
        ...jsonBody(toMemePayload(editVal)),
      });
      showToast("success", "Saved");
      setEditId(null);
      await refresh();
    });
  };

  const remove = async (id) => {
    await run(async () => {
      await fetchJson(endpoints.memes.remove(id), { method: "DELETE" });
      showToast("success", "Deleted");
      await refresh();
    });
  };

  return (
    <SectionCard
      label={label}
      count={isLoading ? null : items.length}
      canWrite={canWrite}
      onAdd={() => setAdding(true)}
    >
      {cap.visible.map((item) => (
        <div key={item.system_id} className={rowCls}>
          {editId === item.system_id ? (
            <div>
              <MemeForm
                val={editVal}
                setVal={setEditVal}
                ownerType={ownerType}
                ownerId={ownerId}
              />
              <SaveCancel onSave={saveEdit} onCancel={() => setEditId(null)} />
            </div>
          ) : (
            <div className="flex gap-2 items-start">
              <MemeView item={item} />
              <ItemActions
                canWrite={canWrite}
                onEdit={() => {
                  setEditId(item.system_id);
                  setEditVal(emptyMeme(item));
                }}
                onDelete={() => remove(item.system_id)}
              />
            </div>
          )}
        </div>
      ))}
      <ShowAllToggle {...cap.toggle} />
      {adding && (
        <DraftPopup
          title={`Add to ${label}`}
          onClose={() => {
            setDraft(emptyMeme());
            setAdding(false);
          }}
        >
          <MemeForm
            val={draft}
            setVal={setDraft}
            ownerType={ownerType}
            ownerId={ownerId}
          />
          <SaveCancel
            onSave={commit}
            onCancel={() => {
              setDraft(emptyMeme());
              setAdding(false);
            }}
          />
        </DraftPopup>
      )}
      {!items.length &&
        !adding &&
        (isLoading ? (
          <p className="text-xs text-text-faint">Loading...</p>
        ) : (
          <EmptyHint />
        ))}
    </SectionCard>
  );
}
