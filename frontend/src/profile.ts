export function profileMessage(status: number, userId?: string): string {
  if (status === 401) return "ログインが必要です。";
  if (status === 200 && userId) return `ユーザーID: ${userId}`;
  return "ユーザー情報を取得できません。";
}
