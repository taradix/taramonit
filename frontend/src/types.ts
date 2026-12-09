export interface ServiceStatus {
  name: string;
  status: 'up' | 'down' | 'unknown';
  availability_24h: number | null;
}

export interface OverallStatus {
  status: 'operational' | 'degraded' | 'unknown';
  services: ServiceStatus[];
}

function isServiceStatus(data: unknown): data is ServiceStatus {
  return typeof data === 'object' && data !== null
    && 'name' in data && typeof data.name === 'string'
    && 'status' in data && typeof data.status === 'string'
    && 'availability_24h' in data && (typeof data.availability_24h === 'number' || data.availability_24h === null)
}

export function isOverallStatus(data: unknown): data is OverallStatus {
  return typeof data === 'object' && data !== null
    && 'services' in data && Array.isArray(data.services) && data.services.every(isServiceStatus)
}
