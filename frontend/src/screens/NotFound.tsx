import { ButtonLink } from "../components/ui";
import { useTitle } from "../lib/hooks";

export function NotFound({ what = "This page does not exist." }: { what?: string }) {
  useTitle("Not found");
  return (
    <div className="max-w-[60ch] py-10">
      <h1 className="text-title">{what}</h1>
      <p className="mt-3 text-lead">It may have been deleted, or the address may be wrong.</p>
      <div className="mt-6">
        <ButtonLink href="/">Go to Assignments</ButtonLink>
      </div>
    </div>
  );
}
