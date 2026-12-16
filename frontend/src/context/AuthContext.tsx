import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, clearTokens, getAccessToken, setTokens } from "../api/client";

export interface AdminUser {
  id: number;
  email: string;
  full_name: string;
  business_name: string;
  phone: string;
}

interface AuthContextValue {
  user: AdminUser | null;
  needsSetup: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  setupOwner: (payload: {
    full_name: string;
    business_name: string;
    email: string;
    phone: string;
    password: string;
    initial_capital: number;
  }) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AdminUser | null>(null);
  const [needsSetup, setNeedsSetup] = useState(false);
  const [loading, setLoading] = useState(true);

  const bootstrap = useCallback(async () => {
    try {
      const st = await apiRequest<{ needs_setup: boolean }>("/auth/setup-status");
      setNeedsSetup(st.needs_setup);
      if (!st.needs_setup && getAccessToken()) {
        const me = await apiRequest<AdminUser>("/auth/me");
        setUser(me);
      } else {
        setUser(null);
      }
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const login = async (email: string, password: string) => {
    const res = await apiRequest<{ access_token: string; refresh_token: string; user: AdminUser }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    setNeedsSetup(false);
  };

  const setupOwner = async (payload: {
    full_name: string;
    business_name: string;
    email: string;
    phone: string;
    password: string;
    initial_capital: number;
  }) => {
    const res = await apiRequest<{ access_token: string; refresh_token: string; user: AdminUser }>("/auth/setup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    setNeedsSetup(false);
  };

  const logout = () => {
    clearTokens();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, needsSetup, loading, login, setupOwner, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
