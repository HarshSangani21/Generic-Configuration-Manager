import React, { useState, useEffect, useRef } from 'react';
import {
  Lock,
  Unlock,
  Eye,
  EyeOff,
  Trash2,
  Edit3,
  Plus,
  Key,
  RefreshCw,
  User,
  LogOut,
  Settings,
  Folder,
  Layers,
  ArrowLeft,
  Copy,
  Check,
  Activity,
  Database,
  AlertTriangle,
  History,
  X
} from 'lucide-react';
import { api } from './services/api';

export default function App() {
  const [currentPage, setCurrentPage] = useState('login'); // login | register | dashboard
  const [user, setUser] = useState(null);
  const [org, setOrg] = useState(null);
  
  // Navigation
  const [activeTab, setActiveTab] = useState('projects'); // projects | settings
  const [selectedProject, setSelectedProject] = useState(null); // project object
  const [selectedEnv, setSelectedEnv] = useState(null); // env object

  // Form states
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [registerEmail, setRegisterEmail] = useState('');
  const [registerPassword, setRegisterPassword] = useState('');
  const [registerFullName, setRegisterFullName] = useState('');
  const [registerOrgName, setRegisterOrgName] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Loaded data
  const [projects, setProjects] = useState([]);
  const [environments, setEnvironments] = useState([]);
  const [configs, setConfigs] = useState({}); // key -> config object
  const [apiKeys, setApiKeys] = useState([]);
  const [selectedConfigHistory, setSelectedConfigHistory] = useState(null); // { key, historyList }

  // Modals
  const [showProjectModal, setShowProjectModal] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');
  const [newProjectDesc, setNewProjectDesc] = useState('');

  const [showEnvModal, setShowEnvModal] = useState(false);
  const [newEnvName, setNewEnvName] = useState('');
  const [newEnvColor, setNewEnvColor] = useState('#8B5CF6');

  const [showConfigModal, setShowConfigModal] = useState(false);
  const [newConfigKey, setNewConfigKey] = useState('');
  const [newConfigValue, setNewConfigValue] = useState('');
  const [newConfigType, setNewConfigType] = useState('string');
  const [newConfigDesc, setNewConfigDesc] = useState('');
  const [newConfigSecret, setNewConfigSecret] = useState(false);
  const [editingConfigKey, setEditingConfigKey] = useState(null); // if editing

  const [showApiKeyModal, setShowApiKeyModal] = useState(false);
  const [newApiKeyLabel, setNewApiKeyLabel] = useState('');
  const [newApiKeyPermission, setNewApiKeyPermission] = useState('read');
  const [newApiKeyEnvId, setNewApiKeyEnvId] = useState('');
  const [newApiKeyDays, setNewApiKeyDays] = useState(30);
  const [createdPlaintextKey, setCreatedPlaintextKey] = useState(null);

  // SSE Live sync states
  const [sseStatus, setSseStatus] = useState('offline'); // offline | connecting | connected
  const [highlightedRow, setHighlightedRow] = useState(null); // key of updated row
  const eventSourceRef = useRef(null);

  // Check auth on load
  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (token) {
      loadUserProfile();
    }

    const handleAuthExpired = () => {
      setUser(null);
      setOrg(null);
      setCurrentPage('login');
      setErrorMsg('Session expired. Please log in again.');
    };

    window.addEventListener('auth-expired', handleAuthExpired);
    return () => window.removeEventListener('auth-expired', handleAuthExpired);
  }, []);

  // Fetch projects and org if logged in
  useEffect(() => {
    if (user && currentPage === 'dashboard') {
      loadProjects();
      loadOrg();
    }
  }, [user, currentPage]);

  // Handle environment load & SSE Stream connection
  useEffect(() => {
    if (selectedProject && selectedEnv) {
      loadConfigs();
      connectSSE();
    } else {
      disconnectSSE();
    }
    return () => disconnectSSE();
  }, [selectedProject, selectedEnv]);

  // Load API keys when project page opens
  useEffect(() => {
    if (selectedProject) {
      loadApiKeys();
      loadEnvironments();
    }
  }, [selectedProject]);

  // --- API Handlers ---
  const loadUserProfile = async () => {
    try {
      const u = await api.auth.me();
      setUser(u);
      setCurrentPage('dashboard');
    } catch (err) {
      localStorage.removeItem('access_token');
    }
  };

  const loadOrg = async () => {
    try {
      const o = await api.organizations.get();
      setOrg(o);
    } catch (err) {
      console.error('Failed to load organization details', err);
    }
  };

  const loadProjects = async () => {
    try {
      const p = await api.projects.list();
      setProjects(p);
    } catch (err) {
      setErrorMsg('Failed to load projects');
    }
  };

  const loadEnvironments = async () => {
    if (!selectedProject) return;
    try {
      const envs = await api.environments.list(selectedProject.slug);
      setEnvironments(envs);
    } catch (err) {
      setErrorMsg('Failed to load environments');
    }
  };

  const loadConfigs = async () => {
    if (!selectedProject || !selectedEnv) return;
    try {
      const list = await api.configs.list(selectedProject.slug, selectedEnv.slug);
      // Convert list to mapped dictionary
      const mapped = {};
      list.forEach(c => {
        mapped[c.key] = c;
      });
      setConfigs(mapped);
    } catch (err) {
      setErrorMsg('Failed to load configurations');
    }
  };

  const loadApiKeys = async () => {
    if (!selectedProject) return;
    try {
      const keys = await api.apiKeys.list(selectedProject.slug);
      setApiKeys(keys);
    } catch (err) {
      setErrorMsg('Failed to load API keys');
    }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    try {
      const res = await api.auth.login(loginEmail, loginPassword);
      localStorage.setItem('access_token', res.access_token);
      localStorage.setItem('refresh_token', res.refresh_token);
      setUser(res.user);
      setCurrentPage('dashboard');
    } catch (err) {
      setErrorMsg(err.message || 'Login failed');
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    try {
      const res = await api.auth.register({
        email: registerEmail,
        password: registerPassword,
        full_name: registerFullName,
        org_name: registerOrgName
      });
      localStorage.setItem('access_token', res.access_token);
      localStorage.setItem('refresh_token', res.refresh_token);
      setUser(res.user);
      setCurrentPage('dashboard');
    } catch (err) {
      setErrorMsg(err.message || 'Registration failed');
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    setUser(null);
    setOrg(null);
    setSelectedProject(null);
    setSelectedEnv(null);
    setCurrentPage('login');
    disconnectSSE();
  };

  // --- Creation & Deletion ---
  const handleCreateProject = async (e) => {
    e.preventDefault();
    try {
      await api.projects.create({ name: newProjectName, description: newProjectDesc });
      setNewProjectName('');
      setNewProjectDesc('');
      setShowProjectModal(false);
      loadProjects();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleCreateEnvironment = async (e) => {
    e.preventDefault();
    try {
      await api.environments.create(selectedProject.slug, {
        name: newEnvName,
        color: newEnvColor,
        sort_order: environments.length
      });
      setNewEnvName('');
      setShowEnvModal(false);
      loadEnvironments();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleCreateConfig = async (e) => {
    e.preventDefault();
    try {
      let val = newConfigValue;
      if (newConfigType === 'integer') val = parseInt(newConfigValue, 10);
      if (newConfigType === 'boolean') val = newConfigValue === 'true';
      if (newConfigType === 'json') val = JSON.parse(newConfigValue);

      if (editingConfigKey) {
        // Update
        await api.configs.update(selectedProject.slug, selectedEnv.slug, editingConfigKey, {
          value: val,
          description: newConfigDesc,
          is_secret: newConfigSecret
        });
      } else {
        // Create
        await api.configs.create(selectedProject.slug, selectedEnv.slug, {
          key: newConfigKey,
          value: val,
          value_type: newConfigType,
          description: newConfigDesc,
          is_secret: newConfigSecret
        });
      }

      setShowConfigModal(false);
      clearConfigForm();
      loadConfigs();
    } catch (err) {
      alert(err.message || 'Invalid config inputs (verify JSON format if using JSON type)');
    }
  };

  const handleDeleteConfig = async (key) => {
    if (!confirm(`Are you sure you want to delete config key '${key}'?`)) return;
    try {
      await api.configs.delete(selectedProject.slug, selectedEnv.slug, key);
      loadConfigs();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleGenerateApiKey = async (e) => {
    e.preventDefault();
    try {
      const res = await api.apiKeys.create(selectedProject.slug, {
        label: newApiKeyLabel,
        permission: newApiKeyPermission,
        environment_id: newApiKeyEnvId ? newApiKeyEnvId : null,
        expires_in_days: newApiKeyDays ? parseInt(newApiKeyDays, 10) : null
      });
      setCreatedPlaintextKey(res.api_key);
      setNewApiKeyLabel('');
      loadApiKeys();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleRevokeApiKey = async (id) => {
    if (!confirm('Are you sure you want to revoke this API key? Applications using it will immediately lose access.')) return;
    try {
      await api.apiKeys.delete(selectedProject.slug, id);
      loadApiKeys();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleRollback = async (key, version) => {
    if (!confirm(`Are you sure you want to rollback key '${key}' to version ${version}?`)) return;
    try {
      await api.configs.rollback(selectedProject.slug, selectedEnv.slug, key, version);
      setSelectedConfigHistory(null); // Close history view
      loadConfigs();
    } catch (err) {
      alert(err.message);
    }
  };

  const openEditConfigModal = (config) => {
    setEditingConfigKey(config.key);
    setNewConfigKey(config.key);
    setNewConfigType(config.value_type);
    setNewConfigDesc(config.description || '');
    setNewConfigSecret(config.is_secret);
    
    let rawVal = config.value;
    if (config.value_type === 'json') rawVal = JSON.stringify(config.value, null, 2);
    setNewConfigValue(rawVal === null || rawVal === undefined ? '' : String(rawVal));
    
    setShowConfigModal(true);
  };

  const openHistoryView = async (key) => {
    try {
      const h = await api.configs.history(selectedProject.slug, selectedEnv.slug, key);
      setSelectedConfigHistory({ key, historyList: h });
    } catch (err) {
      alert('Failed to load history');
    }
  };

  const clearConfigForm = () => {
    setEditingConfigKey(null);
    setNewConfigKey('');
    setNewConfigValue('');
    setNewConfigType('string');
    setNewConfigDesc('');
    setNewConfigSecret(false);
  };

  // --- Real-time Server-Sent Events (SSE) ---
  const connectSSE = async () => {
    disconnectSSE();
    setSseStatus('connecting');

    // To subscribe, we need to generate a read token. Since we are inside the UI,
    // we can generate a short-lived API key scoped to the environment to authenticate the SSE connection,
    // or pass the header token. Since EventSource doesn't support headers, we pass the API Key as a query param.
    // Let's find/create a temporary API key or use one of the existing keys.
    // Better: let's query the API keys and find an active one, or temporarily generate one.
    // Wait, let's create a read-only token scoped to this env to start the SSE stream.
    try {
      const tempKeyRes = await api.apiKeys.create(selectedProject.slug, {
        label: `UI-SSE-Temp-${Date.now()}`,
        permission: 'read',
        environment_id: selectedEnv.id,
        expires_in_days: 1
      });
      const tempKey = tempKeyRes.api_key;
      
      const sseUrl = `http://localhost:8000/api/v1/config/${selectedProject.slug}/${selectedEnv.slug}/stream?api_key=${tempKey}`;
      const es = new EventSource(sseUrl);

      es.onopen = () => {
        setSseStatus('connected');
      };

      es.onerror = () => {
        setSseStatus('connecting');
      };

      es.addEventListener('config_updated', (e) => {
        const payload = JSON.parse(e.data);
        console.log('📡 SSE Update received:', payload);
        
        // Update configs map in UI dynamically
        setConfigs(prev => {
          const updated = { ...prev };
          if (payload.value === null) {
            // Delete key
            delete updated[payload.key];
          } else {
            // Upsert key
            updated[payload.key] = {
              ...updated[payload.key],
              key: payload.key,
              value: payload.value,
              version: payload.version,
              updated_at: new Date().toISOString()
            };
          }
          return updated;
        });

        // Trigger row highlight animation
        setHighlightedRow(payload.key);
        setTimeout(() => {
          setHighlightedRow(null);
        }, 2500);
      });

      eventSourceRef.current = es;
      
      // Cleanup the temporary API Key from database after starting SSE
      await api.apiKeys.delete(selectedProject.slug, tempKeyRes.details.id);
    } catch (err) {
      console.error('Failed to establish SSE stream:', err);
      setSseStatus('offline');
    }
  };

  const disconnectSSE = () => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    setSseStatus('offline');
  };

  // --- Copy Helper ---
  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    alert('Copied to clipboard!');
  };

  // --- RENDER PAGES ---
  
  // Login Page
  if (currentPage === 'login') {
    return (
      <div className="auth-container">
        <div className="modal-content animate-scale-in" style={{ maxWidth: '420px' }}>
          <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
            <div className="logo-icon" style={{ margin: '0 auto 1rem', width: '48px', height: '48px', fontSize: '1.5rem' }}>P</div>
            <h2>Prudential Config Manager</h2>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginTop: '0.5rem' }}>Log in to manage configurations</p>
          </div>

          {errorMsg && <div className="badge badge-danger" style={{ display: 'block', width: '100%', padding: '0.75rem', marginBottom: '1rem', borderRadius: '8px' }}>{errorMsg}</div>}

          <form onSubmit={handleLogin}>
            <div className="form-group">
              <label className="form-label">Email Address</label>
              <input type="email" required className="form-input" value={loginEmail} onChange={e => setLoginEmail(e.target.value)} placeholder="name@company.com" />
            </div>
            <div className="form-group">
              <label className="form-label">Password</label>
              <input type="password" required className="form-input" value={loginPassword} onChange={e => setLoginPassword(e.target.value)} placeholder="••••••••" />
            </div>
            <button type="submit" className="btn btn-primary" style={{ width: '100%', marginTop: '1rem' }}>
              <Unlock size={18} /> Sign In
            </button>
          </form>

          <div style={{ textAlign: 'center', marginTop: '1.5rem', fontSize: '0.88rem' }}>
            <span style={{ color: 'var(--text-secondary)' }}>New here? </span>
            <span style={{ color: '#8B5CF6', cursor: 'pointer', fontWeight: 600 }} onClick={() => { setCurrentPage('register'); setErrorMsg(''); }}>Create Organization</span>
          </div>
        </div>
      </div>
    );
  }

  // Register Page
  if (currentPage === 'register') {
    return (
      <div className="auth-container">
        <div className="modal-content animate-scale-in" style={{ maxWidth: '460px' }}>
          <div style={{ textAlign: 'center', marginBottom: '1.5rem' }}>
            <div className="logo-icon" style={{ margin: '0 auto 1rem', width: '48px', height: '48px', fontSize: '1.5rem' }}>P</div>
            <h2>Onboard Organization</h2>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginTop: '0.5rem' }}>Register a new organization tenant workspace</p>
          </div>

          {errorMsg && <div className="badge badge-danger" style={{ display: 'block', width: '100%', padding: '0.75rem', marginBottom: '1rem', borderRadius: '8px' }}>{errorMsg}</div>}

          <form onSubmit={handleRegister}>
            <div className="form-group">
              <label className="form-label">Organization Name</label>
              <input type="text" required className="form-input" value={registerOrgName} onChange={e => setRegisterOrgName(e.target.value)} placeholder="e.g. Acme Corp" />
            </div>
            <div className="form-group">
              <label className="form-label">Full Name</label>
              <input type="text" required className="form-input" value={registerFullName} onChange={e => setRegisterFullName(e.target.value)} placeholder="John Doe" />
            </div>
            <div className="form-group">
              <label className="form-label">Email Address</label>
              <input type="email" required className="form-input" value={registerEmail} onChange={e => setRegisterEmail(e.target.value)} placeholder="john@acme.com" />
            </div>
            <div className="form-group">
              <label className="form-label">Password</label>
              <input type="password" required className="form-input" value={registerPassword} onChange={e => setRegisterPassword(e.target.value)} placeholder="At least 8 characters" />
            </div>
            <button type="submit" className="btn btn-primary" style={{ width: '100%', marginTop: '1rem' }}>
              <Plus size={18} /> Register Org
            </button>
          </form>

          <div style={{ textAlign: 'center', marginTop: '1.5rem', fontSize: '0.88rem' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Already registered? </span>
            <span style={{ color: '#8B5CF6', cursor: 'pointer', fontWeight: 600 }} onClick={() => { setCurrentPage('login'); setErrorMsg(''); }}>Sign In</span>
          </div>
        </div>
      </div>
    );
  }

  // Dashboard Page
  return (
    <div className="app-container">
      {/* Sidebar */}
      <div className="sidebar">
        <div className="org-header">
          <div className="logo-icon">P</div>
          <div>
            <h4 style={{ fontSize: '0.95rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '170px' }}>
              {org?.name || 'Loading org...'}
            </h4>
            <span className="badge badge-neutral" style={{ fontSize: '0.65rem', padding: '0.1rem 0.4rem', marginTop: '0.2rem' }}>
              Tenant Workspace
            </span>
          </div>
        </div>

        <div className="nav-links">
          <div className={`nav-link ${activeTab === 'projects' && !selectedProject ? 'active' : ''}`} onClick={() => { setSelectedProject(null); setSelectedEnv(null); setActiveTab('projects'); }}>
            <Folder size={18} /> Projects
          </div>
          
          {selectedProject && (
            <div className="nav-link active" style={{ paddingLeft: '2rem', fontSize: '0.9rem', cursor: 'default' }}>
              <Layers size={16} /> {selectedProject.name}
            </div>
          )}

          <div className={`nav-link ${activeTab === 'settings' ? 'active' : ''}`} onClick={() => { setSelectedProject(null); setSelectedEnv(null); setActiveTab('settings'); }}>
            <Settings size={18} /> Org Settings
          </div>
        </div>

        <div className="user-profile">
          <div className="user-info">
            <div className="avatar">{user?.full_name?.charAt(0).toUpperCase() || 'U'}</div>
            <div style={{ overflow: 'hidden', maxWidth: '140px' }}>
              <h5 style={{ fontSize: '0.88rem', textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>{user?.full_name}</h5>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.75rem', textTransform: 'capitalize' }}>{user?.role}</p>
            </div>
          </div>
          <button className="btn btn-secondary" style={{ padding: '0.4rem', borderRadius: '6px' }} onClick={handleLogout} title="Logout">
            <LogOut size={16} />
          </button>
        </div>
      </div>

      {/* Main Panel Content */}
      <div className="main-content">
        
        {/* --- ORG SETTINGS TAB --- */}
        {activeTab === 'settings' && (
          <div className="animate-fade-in" style={{ maxWidth: '600px' }}>
            <h1 style={{ marginBottom: '0.5rem' }}>Workspace Settings</h1>
            <p style={{ color: 'var(--text-secondary)', marginBottom: '2rem' }}>Manage organization information and API billing</p>
            
            <div className="card highlight">
              <h3 style={{ marginBottom: '1.5rem' }}>Edit Workspace Details</h3>
              <form onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await api.organizations.update({ name: org.name });
                  alert('Workspace updated successfully!');
                  loadOrg();
                } catch (err) {
                  alert(err.message);
                }
              }}>
                <div className="form-group">
                  <label className="form-label">Organization ID (Read-only)</label>
                  <input type="text" readOnly className="form-input" style={{ opacity: 0.6 }} value={org?.id || ''} />
                </div>
                <div className="form-group">
                  <label className="form-label">Workspace URL Slug (Read-only)</label>
                  <input type="text" readOnly className="form-input" style={{ opacity: 0.6 }} value={org?.slug || ''} />
                </div>
                <div className="form-group">
                  <label className="form-label">Organization Name</label>
                  <input type="text" className="form-input" value={org?.name || ''} onChange={e => setOrg({...org, name: e.target.value})} />
                </div>
                {user?.role === 'owner' && (
                  <button type="submit" className="btn btn-primary" style={{ marginTop: '1rem' }}>Save Changes</button>
                )}
              </form>
            </div>
          </div>
        )}

        {/* --- PROJECTS TAB --- */}
        {activeTab === 'projects' && !selectedProject && (
          <div className="animate-fade-in">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2rem' }}>
              <div>
                <h1>Projects</h1>
                <p style={{ color: 'var(--text-secondary)' }}>Centralized applications under this organization</p>
              </div>
              {user?.role !== 'viewer' && (
                <button className="btn btn-primary" onClick={() => setShowProjectModal(true)}>
                  <Plus size={18} /> New Project
                </button>
              )}
            </div>

            <div className="grid-cols-3">
              {projects.map(p => (
                <div key={p.id} className="card highlight" onClick={() => setSelectedProject(p)}>
                  <h3 style={{ marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Folder size={20} style={{ color: '#8B5CF6' }} /> {p.name}
                  </h3>
                  <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', minHeight: '3.6rem' }}>
                    {p.description || 'No description provided.'}
                  </p>
                  <div style={{ marginTop: '1.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    <span>Slug: {p.slug}</span>
                    <span>Created: {new Date(p.created_at).toLocaleDateString()}</span>
                  </div>
                </div>
              ))}

              {projects.length === 0 && (
                <div className="card" style={{ gridColumn: '1/-1', textAlign: 'center', padding: '3rem', color: 'var(--text-secondary)' }}>
                  <Folder size={48} style={{ margin: '0 auto 1rem', opacity: 0.3 }} />
                  <h3>No Projects Created</h3>
                  <p style={{ marginTop: '0.5rem' }}>Get started by creating your first software project.</p>
                </div>
              )}
            </div>
          </div>
        )}

        {/* --- SELECTED PROJECT PAGE --- */}
        {selectedProject && !selectedEnv && (
          <div className="animate-fade-in">
            {/* Header / Breadcrumb */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '2rem' }}>
              <button className="btn btn-secondary" style={{ padding: '0.5rem' }} onClick={() => setSelectedProject(null)}>
                <ArrowLeft size={18} />
              </button>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
                  <span>Projects</span>
                  <span>/</span>
                  <span style={{ color: 'white' }}>{selectedProject.name}</span>
                </div>
                <h1 style={{ marginTop: '0.25rem' }}>{selectedProject.name}</h1>
              </div>
            </div>

            {/* Environments Card Section */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
              <h2>Environments</h2>
              {user?.role !== 'viewer' && (
                <button className="btn btn-primary" onClick={() => setShowEnvModal(true)}>
                  <Plus size={18} /> New Environment
                </button>
              )}
            </div>

            <div className="grid-cols-3" style={{ marginBottom: '3rem' }}>
              {environments.map(e => (
                <div key={e.id} className="card highlight" onClick={() => setSelectedEnv(e)}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                    <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <Layers size={18} style={{ color: e.color }} /> {e.name}
                    </h3>
                    <span className="badge" style={{ backgroundColor: `${e.color}15`, color: e.color, border: `1px solid ${e.color}30` }}>
                      Active
                    </span>
                  </div>
                  <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem' }}>Slug: {e.slug}</p>
                </div>
              ))}

              {environments.length === 0 && (
                <div className="card" style={{ gridColumn: '1/-1', textAlign: 'center', padding: '2.5rem', color: 'var(--text-secondary)' }}>
                  <Layers size={36} style={{ margin: '0 auto 0.75rem', opacity: 0.3 }} />
                  <h4>No Environments Configured</h4>
                  <p style={{ fontSize: '0.88rem', marginTop: '0.25rem' }}>Create environments like 'development', 'staging', or 'production'.</p>
                </div>
              )}
            </div>

            {/* API Keys Section */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
              <h2>API Authorization Keys</h2>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '2rem' }}>
              {/* Generate Key Column */}
              {user?.role !== 'viewer' ? (
                <div className="card">
                  <h3 style={{ marginBottom: '1.5rem' }}>Generate Client Token</h3>
                  <form onSubmit={handleGenerateApiKey}>
                    <div className="form-group">
                      <label className="form-label">Label / Name</label>
                      <input type="text" required className="form-input" value={newApiKeyLabel} onChange={e => setNewApiKeyLabel(e.target.value)} placeholder="e.g. Payment Gateway Client" />
                    </div>
                    <div className="form-group">
                      <label className="form-label">Scope Restriction</label>
                      <select className="form-input" value={newApiKeyEnvId} onChange={e => setNewApiKeyEnvId(e.target.value)}>
                        <option value="">Full Project-Wide Access (All Environments)</option>
                        {environments.map(env => (
                          <option key={env.id} value={env.id}>Scoped to: {env.name}</option>
                        ))}
                      </select>
                    </div>
                    <div className="form-group">
                      <label className="form-label">Permission Scope</label>
                      <select className="form-input" value={newApiKeyPermission} onChange={e => setNewApiKeyPermission(e.target.value)}>
                        <option value="read">Read Only (Default - safe for apps)</option>
                        <option value="read_write">Read & Write (Admin rights)</option>
                      </select>
                    </div>
                    <div className="form-group">
                      <label className="form-label">Expiration (Days)</label>
                      <input type="number" className="form-input" value={newApiKeyDays} onChange={e => setNewApiKeyDays(e.target.value)} placeholder="Never expires if blank" />
                    </div>
                    <button type="submit" className="btn btn-primary" style={{ width: '100%', marginTop: '1rem' }}>
                      <Key size={18} /> Generate Key
                    </button>
                  </form>
                </div>
              ) : (
                <div className="card" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
                  <Lock size={32} style={{ marginBottom: '0.5rem' }} />
                  <p>API Key generation requires admin role</p>
                </div>
              )}

              {/* Active Keys Table */}
              <div className="table-container">
                <table className="custom-table">
                  <thead>
                    <tr>
                      <th>Label</th>
                      <th>Prefix</th>
                      <th>Scope / Env</th>
                      <th>Permission</th>
                      <th>Created</th>
                      {user?.role !== 'viewer' && <th>Action</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {apiKeys.map(k => (
                      <tr key={k.id}>
                        <td style={{ fontWeight: 600 }}>{k.label}</td>
                        <td><code>{k.key_prefix}</code></td>
                        <td>
                          {k.environment_id ? (
                            <span className="badge badge-neutral" style={{ fontSize: '0.75rem' }}>
                              {environments.find(e => e.id === k.environment_id)?.name || 'Scoped Environment'}
                            </span>
                          ) : (
                            <span className="badge badge-success" style={{ fontSize: '0.75rem' }}>Project Wide</span>
                          )}
                        </td>
                        <td>
                          <span className={k.permission === 'read_write' ? 'badge badge-warning' : 'badge badge-neutral'}>
                            {k.permission === 'read_write' ? 'Read/Write' : 'Read Only'}
                          </span>
                        </td>
                        <td style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                          {new Date(k.created_at).toLocaleDateString()}
                        </td>
                        {user?.role !== 'viewer' && (
                          <td>
                            <button className="btn btn-secondary" style={{ padding: '0.4rem', border: '1px solid rgba(239, 68, 68, 0.2)', color: 'var(--color-danger)' }} onClick={() => handleRevokeApiKey(k.id)}>
                              <Trash2 size={14} />
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                    {apiKeys.length === 0 && (
                      <tr>
                        <td colSpan={user?.role !== 'viewer' ? 6 : 5} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                          No API Keys exist. Generate one on the left.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* --- SELECTED ENVIRONMENT CONFIGURATION PAGE --- */}
        {selectedProject && selectedEnv && (
          <div className="animate-fade-in">
            {/* Header / Breadcrumb */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                <button className="btn btn-secondary" style={{ padding: '0.5rem' }} onClick={() => setSelectedEnv(null)}>
                  <ArrowLeft size={18} />
                </button>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
                    <span style={{ cursor: 'pointer' }} onClick={() => setSelectedEnv(null)}>{selectedProject.name}</span>
                    <span>/</span>
                    <span style={{ color: 'white' }}>{selectedEnv.name}</span>
                  </div>
                  <h1 style={{ marginTop: '0.25rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    Configurations 
                    <span className="badge" style={{ backgroundColor: `${selectedEnv.color}15`, color: selectedEnv.color, border: `1px solid ${selectedEnv.color}35`, verticalAlign: 'middle', fontSize: '0.85rem', padding: '0.3rem 0.75rem' }}>
                      {selectedEnv.name}
                    </span>
                  </h1>
                </div>
              </div>

              {/* SSE Connection Status */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
                  <Activity size={14} style={{ color: sseStatus === 'connected' ? 'var(--color-success)' : sseStatus === 'connecting' ? 'var(--color-warning)' : 'var(--color-danger)' }} />
                  <span style={{ color: 'var(--text-secondary)' }}>SSE Sync:</span>
                  <span className={sseStatus === 'connected' ? 'badge badge-success' : sseStatus === 'connecting' ? 'badge badge-warning' : 'badge badge-danger'}>
                    {sseStatus === 'connected' ? 'Live connected' : sseStatus === 'connecting' ? 'Connecting...' : 'Disconnected'}
                  </span>
                </div>
                {user?.role !== 'viewer' && (
                  <button className="btn btn-primary" onClick={() => { clearConfigForm(); setShowConfigModal(true); }}>
                    <Plus size={18} /> Add Config
                  </button>
                )}
              </div>
            </div>

            {/* Configs Table */}
            <div className="table-container">
              <table className="custom-table">
                <thead>
                  <tr>
                    <th>Key</th>
                    <th>Value</th>
                    <th>Type</th>
                    <th>Version</th>
                    <th>Description</th>
                    <th>Last Updated</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.values(configs).map(c => {
                    const isRowHighlighted = highlightedRow === c.key;
                    
                    return (
                      <tr 
                        key={c.key} 
                        style={{ 
                          transition: 'background-color 0.5s ease',
                          backgroundColor: isRowHighlighted ? 'rgba(139, 92, 246, 0.18)' : 'transparent' 
                        }}
                      >
                        <td style={{ fontWeight: 600 }}>
                          {c.is_secret && <Lock size={12} style={{ marginRight: '0.4rem', color: 'var(--color-warning)', verticalAlign: 'middle' }} />}
                          <span style={{ verticalAlign: 'middle' }}>{c.key}</span>
                        </td>
                        <td>
                          {c.is_secret ? (
                            <code style={{ color: 'var(--text-secondary)' }}>••••••</code>
                          ) : (
                            <code>
                              {c.value_type === 'json' ? JSON.stringify(c.value) : String(c.value)}
                            </code>
                          )}
                        </td>
                        <td>
                          <span className="badge badge-neutral" style={{ fontSize: '0.75rem', textTransform: 'uppercase' }}>
                            {c.value_type}
                          </span>
                        </td>
                        <td>
                          <span className="badge badge-neutral" style={{ fontSize: '0.75rem', fontWeight: 'bold' }}>
                            v{c.version}
                          </span>
                        </td>
                        <td style={{ color: 'var(--text-secondary)', maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {c.description || <span style={{ color: 'var(--text-muted)' }}>No description</span>}
                        </td>
                        <td style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                          {new Date(c.updated_at).toLocaleString()}
                        </td>
                        <td>
                          <div style={{ display: 'flex', gap: '0.5rem' }}>
                            {user?.role !== 'viewer' && (
                              <button className="btn btn-secondary" style={{ padding: '0.4rem' }} onClick={() => openEditConfigModal(c)} title="Edit Config">
                                <Edit3 size={14} />
                              </button>
                            )}
                            <button className="btn btn-secondary" style={{ padding: '0.4rem' }} onClick={() => openHistoryView(c.key)} title="View Audit Logs & Rollback">
                              <History size={14} />
                            </button>
                            {user?.role !== 'viewer' && (
                              <button className="btn btn-secondary" style={{ padding: '0.4rem', color: 'var(--color-danger)', border: '1px solid rgba(239, 68, 68, 0.15)' }} onClick={() => handleDeleteConfig(c.key)} title="Delete Config">
                                <Trash2 size={14} />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                  {Object.keys(configs).length === 0 && (
                    <tr>
                      <td colSpan={7} style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
                        <Database size={36} style={{ margin: '0 auto 0.75rem', opacity: 0.2 }} />
                        <p>No configuration keys set in this environment.</p>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

      </div>

      {/* --- MODAL DIALOGS --- */}

      {/* New Project Modal */}
      {showProjectModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Create New Project</h3>
              <button className="btn btn-secondary" style={{ padding: '0.3rem', borderRadius: '50%' }} onClick={() => setShowProjectModal(false)}>
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleCreateProject}>
              <div className="form-group">
                <label className="form-label">Project Name</label>
                <input type="text" required className="form-input" value={newProjectName} onChange={e => setNewProjectName(e.target.value)} placeholder="e.g. User Authentication Service" />
              </div>
              <div className="form-group">
                <label className="form-label">Description</label>
                <textarea className="form-input" style={{ minHeight: '80px', resize: 'vertical' }} value={newProjectDesc} onChange={e => setNewProjectDesc(e.target.value)} placeholder="What does this service do?" />
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowProjectModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Create Project</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* New Environment Modal */}
      {showEnvModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Create Project Environment</h3>
              <button className="btn btn-secondary" style={{ padding: '0.3rem', borderRadius: '50%' }} onClick={() => setShowEnvModal(false)}>
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleCreateEnvironment}>
              <div className="form-group">
                <label className="form-label">Environment Name</label>
                <input type="text" required className="form-input" value={newEnvName} onChange={e => setNewEnvName(e.target.value)} placeholder="e.g. Staging, Production" />
              </div>
              <div className="form-group">
                <label className="form-label">Theme Color Tag</label>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <input type="color" className="form-input" style={{ width: '60px', height: '42px', padding: '0.2rem' }} value={newEnvColor} onChange={e => setNewEnvColor(e.target.value)} />
                  <span style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}>Color identifier for safety and visual separation in UI.</span>
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => setShowEnvModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Create Environment</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Config Item Modal */}
      {showConfigModal && (
        <div className="modal-overlay">
          <div className="modal-content" style={{ maxWidth: '550px' }}>
            <div className="modal-header">
              <h3>{editingConfigKey ? `Edit Configuration Key: ${editingConfigKey}` : 'Add Configuration Item'}</h3>
              <button className="btn btn-secondary" style={{ padding: '0.3rem', borderRadius: '50%' }} onClick={() => { setShowConfigModal(false); clearConfigForm(); }}>
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleCreateConfig}>
              {!editingConfigKey && (
                <div className="form-group">
                  <label className="form-label">Config Key</label>
                  <input type="text" required className="form-input" value={newConfigKey} onChange={e => setNewConfigKey(e.target.value)} placeholder="e.g. database.timeout_ms" />
                </div>
              )}
              
              {!editingConfigKey && (
                <div className="form-group">
                  <label className="form-label">Value Type</label>
                  <select className="form-input" value={newConfigType} onChange={e => { setNewConfigType(e.target.value); setNewConfigValue(''); }}>
                    <option value="string">String (Text)</option>
                    <option value="integer">Integer (Number)</option>
                    <option value="boolean">Boolean (True / False)</option>
                    <option value="json">JSON Object or Array</option>
                  </select>
                </div>
              )}

              <div className="form-group">
                <label className="form-label">Config Value</label>
                {newConfigType === 'boolean' ? (
                  <select className="form-input" value={newConfigValue} onChange={e => setNewConfigValue(e.target.value)}>
                    <option value="">-- Choose Value --</option>
                    <option value="true">True</option>
                    <option value="false">False</option>
                  </select>
                ) : newConfigType === 'json' ? (
                  <textarea required className="form-input" style={{ minHeight: '120px', fontFamily: 'monospace', fontSize: '0.85rem' }} value={newConfigValue} onChange={e => setNewConfigValue(e.target.value)} placeholder='e.g. { "port": 5432, "host": "127.0.0.1" }' />
                ) : (
                  <input type={newConfigType === 'integer' ? 'number' : 'text'} required className="form-input" value={newConfigValue} onChange={e => setNewConfigValue(e.target.value)} placeholder={newConfigType === 'integer' ? 'e.g. 5000' : 'e.g. standard-api-value'} />
                )}
              </div>

              <div className="form-group">
                <label className="form-label">Description</label>
                <input type="text" className="form-input" value={newConfigDesc} onChange={e => setNewConfigDesc(e.target.value)} placeholder="Briefly describe what this config governs..." />
              </div>

              <div className="form-group" style={{ flexDirection: 'row', alignItems: 'center', gap: '0.75rem', marginTop: '1rem' }}>
                <input type="checkbox" id="is_secret_chk" style={{ width: '18px', height: '18px', cursor: 'pointer' }} checked={newConfigSecret} onChange={e => setNewConfigSecret(e.target.checked)} />
                <label htmlFor="is_secret_chk" className="form-label" style={{ cursor: 'pointer', marginBottom: 0 }}>
                  Mark as Secret (Mask values in UI display dashboards)
                </label>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn btn-secondary" onClick={() => { setShowConfigModal(false); clearConfigForm(); }}>Cancel</button>
                <button type="submit" className="btn btn-primary">{editingConfigKey ? 'Save Changes' : 'Add Configuration'}</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* API Key Creation Result Modal (Plaintext display) */}
      {createdPlaintextKey && (
        <div className="modal-overlay">
          <div className="modal-content" style={{ maxWidth: '550px', border: '1px solid var(--color-warning)' }}>
            <div className="modal-header">
              <h3 style={{ color: 'var(--color-warning)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <AlertTriangle /> API Key Token Generated!
              </h3>
            </div>
            <div style={{ marginTop: '1rem' }}>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.92rem', marginBottom: '1.5rem' }}>
                Please copy this API key token and store it securely. For security reasons, **you will not be able to view this token again** once you close this dialog.
              </p>
              
              <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem' }}>
                <input type="text" readOnly className="form-input" style={{ fontFamily: 'monospace', fontSize: '0.9rem', backgroundColor: 'rgba(0, 0, 0, 0.4)', color: 'white' }} value={createdPlaintextKey} />
                <button className="btn btn-secondary" onClick={() => copyToClipboard(createdPlaintextKey)}>
                  <Copy size={16} /> Copy
                </button>
              </div>

              <div className="badge badge-warning" style={{ display: 'block', width: '100%', padding: '0.75rem', borderRadius: '8px', textAlign: 'left', lineHeight: '1.4' }}>
                <strong>Usage Example:</strong> Add <code>X-API-Key: {createdPlaintextKey.slice(0, 12)}...</code> header in your client application request.
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-primary" onClick={() => setCreatedPlaintextKey(null)}>
                I have saved it safely
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Configuration History & Rollback Modal */}
      {selectedConfigHistory && (
        <div className="modal-overlay">
          <div className="modal-content" style={{ maxWidth: '650px' }}>
            <div className="modal-header">
              <h3>Version History: {selectedConfigHistory.key}</h3>
              <button className="btn btn-secondary" style={{ padding: '0.3rem', borderRadius: '50%' }} onClick={() => setSelectedConfigHistory(null)}>
                <X size={16} />
              </button>
            </div>
            <div style={{ maxHeight: '400px', overflowY: 'auto', marginTop: '1rem' }}>
              <div className="table-container">
                <table className="custom-table" style={{ fontSize: '0.85rem' }}>
                  <thead>
                    <tr>
                      <th>Ver</th>
                      <th>Type</th>
                      <th>Old Value</th>
                      <th>New Value</th>
                      <th>Changed At</th>
                      {user?.role !== 'viewer' && <th>Rollback</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {selectedConfigHistory.historyList.map(h => (
                      <tr key={h.id}>
                        <td><span className="badge badge-neutral">v{h.version}</span></td>
                        <td>
                          <span className={h.change_type === 'created' ? 'badge badge-success' : 'badge badge-neutral'} style={{ fontSize: '0.7rem' }}>
                            {h.change_type}
                          </span>
                        </td>
                        <td style={{ fontFamily: 'monospace' }}>{h.old_value !== null ? String(h.old_value) : <span style={{ color: 'var(--text-muted)' }}>none</span>}</td>
                        <td style={{ fontFamily: 'monospace' }}>{h.new_value !== null ? String(h.new_value) : <span style={{ color: 'var(--text-muted)' }}>none</span>}</td>
                        <td style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>{new Date(h.changed_at).toLocaleString()}</td>
                        {user?.role !== 'viewer' && (
                          <td>
                            {h.change_type !== 'deleted' && (
                              <button className="btn btn-secondary" style={{ padding: '0.2rem 0.5rem', fontSize: '0.75rem' }} onClick={() => handleRollback(selectedConfigHistory.key, h.version)}>
                                Rollback
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setSelectedConfigHistory(null)}>Close</button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
