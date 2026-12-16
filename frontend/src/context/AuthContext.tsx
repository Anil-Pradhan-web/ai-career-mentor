import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { loginUser, registerUser, googleLogin as apiGoogleLogin, logoutUser as apiLogoutUser } from "@/services/auth";

export interface AuthUser {
  name: string;
  email: string;
}

interface AuthContextType {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  googleLogin: (credential: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function isJwtExpired(token: string): boolean {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return false;
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    const payload = JSON.parse(atob(padded));
    return typeof payload?.exp === "number" && payload.exp * 1000 < Date.now();
  } catch {
    return true;
  }
}

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // Restore session on initial load
    try {
      const storedToken = localStorage.getItem("token");
      const storedRefresh = localStorage.getItem("refreshToken");
      const storedName = localStorage.getItem("userName");
      const storedEmail = localStorage.getItem("userEmail");

      const hasToken = storedToken && storedToken !== "null" && storedToken !== "undefined";
      const hasRefresh = storedRefresh && storedRefresh !== "null" && storedRefresh !== "undefined";
      const isValidToken = Boolean(hasToken && (!isJwtExpired(storedToken) || hasRefresh));

      if (isValidToken && storedToken) {
        setToken(storedToken);
        const validName = storedName && storedName !== "null" && storedName !== "undefined" ? storedName : "";
        const validEmail = storedEmail && storedEmail !== "null" && storedEmail !== "undefined" ? storedEmail : "";
        if (validName || validEmail) {
          setUser({
            name: validName || "User",
            email: validEmail || "",
          });
        }
      } else {
        localStorage.removeItem("token");
      }
    } catch (e) {
      console.error("Failed to restore session from storage:", e);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const saveAuthSession = (data: { access_token: string; refresh_token?: string; name?: string; email?: string }) => {
    const hasValidAccessToken = Boolean(
      data?.access_token && data.access_token !== "null" && data.access_token !== "undefined"
    );
    if (!hasValidAccessToken) {
      throw new Error("Invalid authentication token received from server.");
    }

    localStorage.setItem("token", data.access_token);
    setToken(data.access_token);

    if (data.refresh_token && data.refresh_token !== "null" && data.refresh_token !== "undefined") {
      localStorage.setItem("refreshToken", data.refresh_token);
    }
    if (data.name && data.name !== "null" && data.name !== "undefined") {
      localStorage.setItem("userName", data.name);
    } else {
      localStorage.removeItem("userName");
    }
    if (data.email && data.email !== "null" && data.email !== "undefined") {
      localStorage.setItem("userEmail", data.email);
    } else {
      localStorage.removeItem("userEmail");
    }

    const safeName = data.name && data.name !== "null" && data.name !== "undefined" ? data.name : "User";
    const safeEmail = data.email && data.email !== "null" && data.email !== "undefined" ? data.email : "";
    setUser({ name: safeName, email: safeEmail });
  };

  const login = async (email: string, password: string) => {
    const data = await loginUser(email, password);
    saveAuthSession(data);
  };

  const register = async (name: string, email: string, password: string) => {
    const data = await registerUser(name, email, password);
    saveAuthSession(data);
  };

  const googleLogin = async (credential: string) => {
    const data = await apiGoogleLogin(credential);
    saveAuthSession(data);
  };

  const logout = () => {
    const rt = localStorage.getItem("refreshToken");
    localStorage.removeItem("token");
    localStorage.removeItem("refreshToken");
    localStorage.removeItem("userName");
    localStorage.removeItem("userEmail");
    setToken(null);
    setUser(null);

    const redirect = () => {
      window.location.href = "/login";
    };

    if (rt && rt !== "null" && rt !== "undefined") {
      void apiLogoutUser(rt).catch(() => {}).finally(redirect);
      return;
    }
    redirect();
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!token,
        isLoading,
        login,
        register,
        googleLogin,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};
