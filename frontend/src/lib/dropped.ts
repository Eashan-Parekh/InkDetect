/** Files dropped on any screen, handed to the "Add an assignment" screen. */
let waiting: File[] = [];

export const dropped = {
  put: (files: File[]) => void (waiting = files),
  take: () => {
    const files = waiting;
    waiting = [];
    return files;
  },
};
