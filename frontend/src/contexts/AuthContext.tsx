import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { User } from '../types';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(() => {
    const raw = localStorage.getItem('ff_user');
    return raw ? JSON.parse(raw) : null;
  });
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('ff_token'));
  const [loading, setLoading] = useState<boolean>(!!localStorage.getItem('ff_token'));
  const skipNextVerifyRef = useRef<boolean>(false);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    if (skipNextVerifyRef.current) {
      skipNextVerifyRef.current = false;
      setLoading(false);
      return;
    }
    api
      .get<User>('/auth/me')
      .then((res) => {
        setUser(res.data);
        localStorage.setItem('ff_user', JSON.stringify(res.data));
      })
      .catch(() => {
        localStorage.removeItem('ff_token');
        localStorage.removeItem('ff_user');
        setToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, [token]);

  const login = async (username: string, password: string): Promise<User> => {
    const res = await api.post<{ access_token: string; user: User }>('/auth/login', { username, password });
    skipNextVerifyRef.current = true;
    localStorage.setItem('ff_token', res.data.access_token);
    localStorage.setItem('ff_user', JSON.stringify(res.data.user));
    setToken(res.data.access_token);
    setUser(res.data.user);
    return res.data.user;
  };

  const logout = () => {
    if (localStorage.getItem('ff_token')) {
      api.post('/auth/logout').catch(() => {});
    }
    localStorage.removeItem('ff_token');
    localStorage.removeItem('ff_user');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
