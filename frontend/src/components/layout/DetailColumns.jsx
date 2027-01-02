// Frontend: the columns of every detail page - media entry, group and entity.
//
//   <DetailColumns>
//     <DetailHeading>titles and scores</DetailHeading>
//     <DetailSide cover={...} beside={...}>what goes under them</DetailSide>
//     <DetailBody>the rest</DetailBody>
//   </DetailColumns>
//
// From lg up the side is the left column and the heading sits on top of the
// body in the right one. Below lg - a phone, or a narrow window on a PC -
// there is one column: the heading, then a small cover with `beside` to its
// right, then the side's children, then the body.
//
// `tight` is the closer spacing the group and entity pages use; give it to
// DetailColumns and DetailBody alike.

export function DetailColumns({ tight = false, children }) {
  return (
    <div
      className={`grid grid-cols-1 gap-6 lg:grid-cols-4 lg:grid-rows-[auto_1fr] lg:gap-x-8 ${
        tight ? "lg:gap-y-6" : "lg:gap-y-10"
      }`}
    >
      {children}
    </div>
  );
}

export function DetailHeading({ children }) {
  return (
    <div className="min-w-0 lg:col-start-2 lg:col-span-3 lg:row-start-1">{children}</div>
  );
}

export function DetailSide({ cover, beside = null, children }) {
  return (
    <div className="min-w-0 flex flex-col gap-6 lg:col-start-1 lg:row-start-1 lg:row-span-2">
      <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] sm:grid-cols-[13rem_minmax(0,1fr)] items-start gap-4 sm:gap-6 lg:flex lg:flex-col lg:items-stretch">
        <div className="min-w-0">{cover}</div>
        <div className="min-w-0 space-y-4 lg:space-y-6 empty:hidden">{beside}</div>
      </div>
      {children}
    </div>
  );
}

export function DetailBody({ tight = false, children }) {
  return (
    <div
      className={`min-w-0 empty:hidden lg:col-start-2 lg:col-span-3 lg:row-start-2 ${
        tight ? "space-y-6" : "space-y-10"
      }`}
    >
      {children}
    </div>
  );
}
