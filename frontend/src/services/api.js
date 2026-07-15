const BASE_URL = 'http://localhost:8000';

const getHeaders = () => {
  const token = localStorage.getItem('access_token');
  const headers = {
    'Content-Type': 'application/json',
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
};

const handleResponse = async (response) => {
  if (response.status === 401) {
    // Attempt token refresh
    const refreshToken = localStorage.getItem('refresh_token');
    if (refreshToken) {
      try {
        const refreshResponse = await fetch(`${BASE_URL}/api/v1/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (refreshResponse.ok) {
          const data = await refreshResponse.json();
          localStorage.setItem('access_token', data.access_token);
          localStorage.setItem('refresh_token', data.refresh_token);
          
          // Note: Caller will need to trigger reload of state, but we return a signal.
          // For simplicity, we refresh and let the caller retry, or clear and redirect.
        } else {
          // Clear tokens and redirect
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
          window.dispatchEvent(new Event('auth-expired'));
          throw new Error('Session expired');
        }
      } catch (err) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.dispatchEvent(new Event('auth-expired'));
        throw new Error('Session expired');
      }
    } else {
      window.dispatchEvent(new Event('auth-expired'));
      throw new Error('Unauthorized');
    }
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Something went wrong');
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
};

const request = async (endpoint, options = {}) => {
  const url = `${BASE_URL}${endpoint}`;
  const config = {
    ...options,
    headers: {
      ...getHeaders(),
      ...options.headers,
    },
  };
  const response = await fetch(url, config);
  return handleResponse(response);
};

export const api = {
  auth: {
    register: (data) => request('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
    login: (email, password) => request('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
    me: () => request('/api/v1/auth/me'),
  },
  organizations: {
    get: () => request('/api/v1/orgs/current'),
    update: (data) => request('/api/v1/orgs/current', {
      method: 'PUT',
      body: JSON.stringify(data),
    })
  },
  projects: {
    list: () => request('/api/v1/projects/'),
    create: (data) => request('/api/v1/projects/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
    get: (slug) => request(`/api/v1/projects/${slug}`),
    update: (slug, data) => request(`/api/v1/projects/${slug}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
    delete: (slug) => request(`/api/v1/projects/${slug}`, {
      method: 'DELETE',
    }),
  },
  environments: {
    list: (projSlug) => request(`/api/v1/projects/${projSlug}/environments/`),
    create: (projSlug, data) => request(`/api/v1/projects/${projSlug}/environments/`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
    update: (projSlug, envSlug, data) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
    delete: (projSlug, envSlug) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}`, {
      method: 'DELETE',
    }),
  },
  configs: {
    list: (projSlug, envSlug) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}/configs/`),
    create: (projSlug, envSlug, data) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}/configs/`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
    update: (projSlug, envSlug, key, data) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}/configs/${key}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
    delete: (projSlug, envSlug, key) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}/configs/${key}`, {
      method: 'DELETE',
    }),
    history: (projSlug, envSlug, key) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}/configs/${key}/history`),
    rollback: (projSlug, envSlug, key, version) => request(`/api/v1/projects/${projSlug}/environments/${envSlug}/configs/${key}/rollback/${version}`, {
      method: 'POST',
    }),
  },
  apiKeys: {
    list: (projSlug) => request(`/api/v1/projects/${projSlug}/api-keys/`),
    create: (projSlug, data) => request(`/api/v1/projects/${projSlug}/api-keys/`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
    delete: (projSlug, keyId) => request(`/api/v1/projects/${projSlug}/api-keys/${keyId}`, {
      method: 'DELETE',
    }),
  },
};
