export interface ServiceStatus {
  name: string;
  status: 'up' | 'down' | 'unknown';
  availability_24h: number | null;
}

export interface OverallStatus {
  status: 'operational' | 'degraded' | 'unknown';
  services: ServiceStatus[];
}

export function isOverallStatus(data: unknown): data is OverallStatus {
  return typeof data === 'object' && data !== null && 'services' in data && Array.isArray(data.services)
}
