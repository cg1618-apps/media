// Frontend: the columns of an entity detail page (person, studio, publisher,
// character, identity), over DetailColumns.
//
// Wide: the cover, rating, links and naming on the left; the heading, one
// Profile card and the body on the right.
// Narrow: the heading, then the cover with the rating, naming and profile
// beside it, the profile's fields one to a row; then the links, then the body.
//
// `tagRows` (a character's appearance and trait) need the full width, so on a
// narrow screen they stay at the top of the body as a card of their own,
// "Appearance & Trait". `profileNote` is a line under the card that holds them.
import { DetailBody, DetailColumns, DetailHeading, DetailSide } from "../layout/DetailColumns";
import { useWideScreen } from "../../hooks/useWideScreen";
import InfoCard from "./InfoCard";

function ProfileCard({ title, fields, note }) {
  const card = <InfoCard title={title} fields={fields} />;
  if (!note) return card;
  return (
    <div className="space-y-1.5">
      {card}
      <p className="text-[10px] text-text-faint">{note}</p>
    </div>
  );
}

export default function EntityColumns({
  heading,
  cover,
  rating = null,
  links = null,
  naming = null,
  profileRows,
  tagRows = [],
  profileNote = null,
  children,
}) {
  const wide = useWideScreen();
  return (
    <DetailColumns tight>
      <DetailHeading>{heading}</DetailHeading>
      <DetailSide
        cover={cover}
        beside={
          wide ? (
            rating
          ) : (
            <>
              {rating}
              {naming}
              <InfoCard title="Profile" fields={profileRows.flat()} />
            </>
          )
        }
      >
        {links}
        {wide && naming}
      </DetailSide>
      <DetailBody tight>
        {wide ? (
          <ProfileCard title="Profile" fields={[...profileRows, ...tagRows]} note={profileNote} />
        ) : (
          tagRows.length > 0 && (
            <ProfileCard title="Appearance & Trait" fields={tagRows} note={profileNote} />
          )
        )}
        {children}
      </DetailBody>
    </DetailColumns>
  );
}
