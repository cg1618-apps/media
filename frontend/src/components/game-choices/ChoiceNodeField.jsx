// Frontend: the `choice_node` field of a structured note section - a save's
// link to an item (a block, a choice or a condition) of its game's choice
// graph.
//
// StructuredSection dispatches on the field type and hands over the owner's id,
// which for a save is the game's. Both halves read the same graph query the
// card does, so the page fetches the graph once however many saves it lists.
import { useChoiceGraph } from "../../api/mutations/useGameChoiceMutations";
import { itemsByLabel } from "./choiceGraphData";

/**
 * The edit control: this game's items grouped Start, Part, Ending, Choice,
 * Condition, or none. A save may sit at any item, a side group's included.
 */
export function ChoiceNodeSelect({ field, gameId, value, onChange, className }) {
  const { data } = useChoiceGraph(gameId);
  const nodes = data?.nodes || [];
  // An item of a side group carries the group's name, so two items of one
  // title in different stories can be told apart.
  const groupName = new Map((data?.groups || []).map((g) => [g.id, g.name]));
  // A link to an item this list does not hold (deleted elsewhere, or not
  // loaded yet) is kept as an option so the select still shows a value.
  const unknown = value && !nodes.some((n) => n.id === value);
  return (
    <select
      value={value || ""}
      aria-label={field.label}
      onChange={(e) => onChange(e.target.value)}
      className={className}
    >
      <option value="">{field.label}: none</option>
      {unknown ? <option value={value}>Unknown item</option> : null}
      {itemsByLabel(nodes).map((group) => (
        <optgroup key={group.key} label={group.label}>
          {group.nodes.map((n) => (
            <option key={n.id} value={n.id}>
              {n.group_id && groupName.has(n.group_id)
                ? `${n.title} · ${groupName.get(n.group_id)}`
                : n.title}
            </option>
          ))}
        </optgroup>
      ))}
    </select>
  );
}

/** The read view: the linked item's title, or nothing at all. */
export function ChoiceNodeName({ field, gameId, value, tagCls }) {
  const { data } = useChoiceGraph(value ? gameId : null);
  const node = (data?.nodes || []).find((n) => n.id === value);
  if (!node) return null;
  return (
    <span className={`${tagCls} normal-case tracking-normal`} title={field.label}>
      {field.label}: {node.title}
    </span>
  );
}
