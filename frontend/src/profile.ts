export function profileMessage(status: number, userId?: string): string {
  if (status === 401) return "ログインが必要です。";
  if (userId) return `ユーザーID: ${userId}`;
  return "ユーザー情報を取得できません。";
}
