export const SERVICE_ACTION_DISABLED_MESSAGE = "服务推荐动作模块已预留，当前 MVP 不生成服务建议。";

export function serviceActionRecommendationReservation(input?: {
  enabled?: boolean;
  generated?: boolean;
}) {
  return {
    reserved: true as const,
    enabled: Boolean(input?.enabled),
    generated: Boolean(input?.generated),
    message: SERVICE_ACTION_DISABLED_MESSAGE
  };
}
