// Frontend: the quotes section. A quote lives in its own `quote` table rather
// than in a `note` row, which is why the notes registry marks it as an
// `external` shape - the registry still supplies its position and label, and
// the page renders it like every other section.
//
// It moved out of NotesTemplate when that component became registry-driven.
import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import QuoteForm, {
  emptyQuote,
  toQuotePayload,
} from "../../../components/forms/QuoteForm";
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
  rowCls,
  tagCls,
  useEntryCap,
} from "./ui";
import FavoriteStar from "../../../components/ui/FavoriteStar";
import LazyImage from "../../../components/ui/LazyImage";

export default function QuoteSection({
  label,
  mediaType,
  entryId,
  canWrite,
  onCount,
}) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const queryKey = ["quotes-by-entry", mediaType, entryId];

  const { data: items = [], isLoading } = useQuery({
    queryKey,
    queryFn: () => fetchJson(endpoints.quotes.byEntry(mediaType, entryId)),
    enabled: !!mediaType && !!entryId,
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
  const [draft, setDraft] = useState(emptyQuote());
  const [editId, setEditId] = useState(null);
  const [editVal, setEditVal] = useState(emptyQuote());
  const cap = useEntryCap(items, {
    keep: (row) => row.system_id === editId,
  });
  const [busy, setBusy] = useState(false);

  // The Quote page reads a different cache key, so both are invalidated.
  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey });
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
      const created = await fetchJson(endpoints.quotes.create(), {
        method: "POST",
        ...jsonBody(
          toQuotePayload(draft, {
            media_type: mediaType,
            entry_id: entryId,
            sort_index: (items.length || 0) + 1,
          }),
        ),
      });
      let attached = true;
      // The quote had no id yet when the image was picked, so ImagePicker
      // could not attach it there - do it now that the row exists.
      if (draft.pending_image_id) {
        try {
          await attachUploadedImage(
            draft.pending_image_id,
            "quote",
            created.system_id,
            "quote",
          );
        } catch (err) {
          attached = false;
          showToast(
            "error",
            err.message || "Quote saved, but attaching the image failed.",
          );
        }
      }
      if (attached) showToast("success", "Added");
      setDraft(emptyQuote());
      setAdding(false);
      await refresh();
    });
  };

  const saveEdit = async () => {
    await run(async () => {
      await fetchJson(endpoints.quotes.patch(editId), {
        method: "PATCH",
        ...jsonBody(toQuotePayload(editVal)),
      });
      showToast("success", "Saved");
      setEditId(null);
      await refresh();
    });
  };

  const remove = async (id) => {
    await run(async () => {
      await fetchJson(endpoints.quotes.remove(id), { method: "DELETE" });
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
      {cap.visible.map((item) => {
        const imageUrl = getQuoteImageUrl(item.image_file);
        return (
          <div
            key={item.system_id}
            className={rowCls}
          >
            {editId === item.system_id ? (
              <div>
                <QuoteForm val={editVal} setVal={setEditVal} />
                <SaveCancel onSave={saveEdit} onCancel={() => setEditId(null)} />
              </div>
            ) : (
              <div className="flex gap-2 items-start">
                <div className="flex-1 space-y-1">
                  {item.text && (
                    <p className="text-sm text-text italic whitespace-pre-wrap">
                      "{item.text}"
                    </p>
                  )}
                  {item.translation && (
                    <p className="text-xs text-text-faint whitespace-pre-wrap">
                      {item.translation}
                    </p>
                  )}
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-[10px] text-text-faint">
                    {item.speaker && (
                      <span className="text-text-faint">— {item.speaker}</span>
                    )}
                    {item.original_source && (
                      <span>quoting {item.original_source}</span>
                    )}
                    {item.episode && <span>{item.episode}</span>}
                    {item.meme_id && (
                      <span className={tagCls}>in a meme</span>
                    )}
                    {item.is_general && (
                      <span className={brandTagCls}>general</span>
                    )}
                    {/* The viewer's own favourite - only with the feature. */}
                    <FavoriteStar kind="quote" item={item} className="px-0.5" />
                    {item.needs_review && (
                      <span className={tagCls}>needs review</span>
                    )}
                    {(item.tags || []).map((t) => (
                      <span
                        key={t}
                        className={tagCls}
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                  {imageUrl && (
                    <LazyImage
                      src={imageUrl}
                      alt=""
                      className="mt-1 max-h-40 border border-border"
                      onError={(e) => {
                        e.currentTarget.style.display = "none";
                      }}
                    />
                  )}
                  {item.link && <LinkPill url={item.link} />}
                </div>
                <ItemActions
                  canWrite={canWrite}
                  onEdit={() => {
                    setEditId(item.system_id);
                    setEditVal(emptyQuote(item));
                  }}
                  onDelete={() => remove(item.system_id)}
                />
              </div>
            )}
          </div>
        );
      })}
      <ShowAllToggle {...cap.toggle} />
      {adding && (
        <DraftPopup
          title={`Add to ${label}`}
          onClose={() => {
            setDraft(emptyQuote());
            setAdding(false);
          }}
        >
          <QuoteForm val={draft} setVal={setDraft} />
          <SaveCancel
            onSave={commit}
            onCancel={() => {
              setDraft(emptyQuote());
              setAdding(false);
            }}
          />
        </DraftPopup>
      )}
      {!items.length && !adding && (
        <p className="text-xs text-text-faint">
          {isLoading ? "Loading..." : "No entries."}
        </p>
      )}
    </SectionCard>
  );
}
