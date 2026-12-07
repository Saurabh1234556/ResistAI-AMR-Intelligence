import { useState } from "react";
import { Lock, UserPlus } from "lucide-react";
import { Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { ErrorState } from "@/components/StateViews";
import { useAuth } from "@/hooks/useAuth";

export function AuthPage({
  initialMode = "login",
  onSuccess,
}: {
  initialMode?: "login" | "register";
  onSuccess: () => void;
}) {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(email, password);
      }
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-6">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>{mode === "login" ? "Sign In to ResistAI" : "Create ResistAI Account"}</CardTitle>
          <button
            type="button"
            onClick={() => {
              setError(null);
              setMode(mode === "login" ? "register" : "login");
            }}
            className="text-xs font-medium text-cyan-600 hover:underline"
          >
            {mode === "login" ? "Need an account? Register" : "Have an account? Sign In"}
          </button>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="auth-email" className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                Email Address
              </label>
              <input
                id="auth-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                placeholder="researcher@org.edu"
              />
            </div>
            <div>
              <label htmlFor="auth-password" className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                Password (min 8 characters)
              </label>
              <input
                id="auth-password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            {error && <ErrorState message={error} />}
            <Button type="submit" disabled={submitting} className="w-full">
              {mode === "login" ? <Lock className="h-4 w-4" /> : <UserPlus className="h-4 w-4" />}
              {submitting ? "Please wait..." : mode === "login" ? "Sign In" : "Register & Sign In"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
