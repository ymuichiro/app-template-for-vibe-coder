export function profileMessage(status: number, userId?: string): string {
  if (status === 401) return "Please sign in.";
  if (userId) return `User ID: ${userId}`;
  return "Could not load your profile.";
}
