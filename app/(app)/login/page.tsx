import { RedirectIfAuthenticated } from "@/components/auth/redirect-if-authenticated";
import { SignInPageContent } from "@/components/auth/sign-in-page-content";
import { PageHeader } from "@/components/layout/page-header";

export default function LoginPage() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <PageHeader
        title="Sign in"
        description="Sign in to manage your profile and saved predictions."
      />
      <RedirectIfAuthenticated>
        <SignInPageContent />
      </RedirectIfAuthenticated>
    </main>
  );
}
