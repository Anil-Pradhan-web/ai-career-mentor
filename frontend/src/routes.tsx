import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import ProtectedRoute from "@/components/ProtectedRoute";
import DashboardLayout from "@/components/layout/DashboardLayout";
import LandingPage from "@/pages/LandingPage";
import LoginPage from "@/pages/auth/LoginPage";
import RegisterPage from "@/pages/auth/RegisterPage";
import OverviewPage from "@/pages/dashboard/OverviewPage";
import ResumePage from "@/pages/dashboard/ResumePage";
import RoadmapPage from "@/pages/dashboard/RoadmapPage";
import MarketPage from "@/pages/dashboard/MarketPage";
import LinkedInPage from "@/pages/dashboard/LinkedInPage";
import InterviewPage from "@/pages/dashboard/InterviewPage";

export default function AppRoutes() {
  return (
    <Routes>
      {/* Public Routes */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      {/* Protected Dashboard Routes */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<OverviewPage />} />
        <Route path="resume" element={<ResumePage />} />
        <Route path="roadmap" element={<RoadmapPage />} />
        <Route path="market" element={<MarketPage />} />
        <Route path="linkedin" element={<LinkedInPage />} />
        <Route path="interview" element={<InterviewPage />} />
      </Route>

      {/* Catch-all Redirect to Root */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
