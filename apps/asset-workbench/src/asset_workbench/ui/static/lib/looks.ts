// Looks: requests that only read something of the open set's frames for the page to show (edit's
// size survey, its resize preview, a keyed frame, the methods a frame refuses), addressed by
// position and stamped with the edit stage's revision the page opened on. A change of what the
// server has open (another game, set, sheet or version; a derive) moves those frames, and a look
// that reaches the server after it is refused: a 409 on the old revision, or no folder at all.
//
// So a change goes after the looks already on their way (they still read the frames they were
// asked of), and a look asked while a change is under way, or after one before the build state
// has been read again, waits (a moment at most: readSoon below). It is then sent only if its revision is still the one the state
// names; otherwise its page is about to be made again on the new frames and the look is dropped:
// it never answers, as one the page had moved past (its callers already give those up).

type Revision = string | null | undefined;

let changesUnderWay = 0;
// Bumped as a change starts and as it ends, so a state read that overlapped one is not trusted.
let changeMoves = 0;
// Whether the edit stage's revision is known since the last change: not until a read made after it.
let stateKnown = true;
// The edit stage's revision the last trusted read named; undefined before any read, null for none.
let readRevision: Revision = undefined;
const onTheirWay = new Set<Promise<unknown>>();
let waiting: (() => void)[] = [];

const held = (): boolean => changesUnderWay > 0 || !stateKnown;

function release(): void {
  if (held()) return;
  const woken = waiting;
  waiting = [];
  woken.forEach((wake) => wake());
}

// What the build state says the edit stage reads now; `startedAt` is changeMoves when it was asked.
export function heardStageRevision(revision: string | null, startedAt: number): void {
  if (startedAt !== changeMoves || changesUnderWay) return;
  readRevision = revision;
  stateKnown = true;
  release();
}

export const readStarted = (): number => changeMoves;

// Whether the page is leaving, or has left, the frames of `revision`: a change it made is under
// way or not read yet, or the state names other frames. What is refused for them is no news.
export const movedPast = (revision: Revision): boolean =>
  held() || (revision != null && readRevision !== undefined && revision !== readRevision);

// `ask` sent now, or once no change holds looks back; never if `revision` is no longer the stage's.
export async function look<T>(revision: Revision, ask: () => Promise<T>): Promise<T> {
  while (held()) await new Promise<void>((wake) => waiting.push(wake));
  if (movedPast(revision)) return new Promise<T>(() => {});
  const asked = ask();
  onTheirWay.add(asked);
  const gone = () => { onTheirWay.delete(asked); };
  asked.then(gone, gone);
  return asked;
}

// A change of what the server has open: `before` (the page's own waits), then the looks on their
// way, then `change`. Until a read after it names the stage's revision, looks wait.
export async function changing<T>(change: () => Promise<T>, before: () => Promise<unknown> = async () => {}): Promise<T> {
  changesUnderWay += 1;
  changeMoves += 1;
  try {
    await before();
    await Promise.allSettled([...onTheirWay]);
    const answer = await change();
    stateKnown = false;
    return answer;
  } finally {
    changesUnderWay -= 1;
    changeMoves += 1;
    if (!stateKnown) readSoon();
    release();
  }
}

// The build page reads the state again after a change, but a change made where nothing does would
// hold looks back for good, with no sign: previews and the size survey would just stop. So if no
// trusted read has answered a moment after the change, one is made here (`readState`, lib/api.ts's
// build.state, which says the revision itself). If even that says nothing (it failed, or another
// change overlapped it and brings its own wait), looks go anyway: a 409 is seen, a freeze is not.
export const READ_AFTER_CHANGE_MS = 3000;
let readState: (() => Promise<unknown>) | null = null;

export function readStateWith(read: () => Promise<unknown>): void {
  readState = read;
}

function readSoon(): void {
  const after = changeMoves;
  setTimeout(() => {
    if (stateKnown || changeMoves !== after) return; // read meanwhile, or a later change waits instead
    const read = readState ? readState() : Promise.resolve();
    read.catch(() => {}).then(() => {
      if (stateKnown || changeMoves !== after) return;
      stateKnown = true;
      release();
    });
  }, READ_AFTER_CHANGE_MS);
}
