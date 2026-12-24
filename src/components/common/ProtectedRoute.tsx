import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAppSelector } from '../../store';
import type { User } from '../../store/slices/authSlice';

/** For pages that need an account. The router has already checked the session. */
const ProtectedRoute: React.FC<{ children: React.ReactNode; requiredRole?: User['role'] }> = ({
  children,
  requiredRole,
}) => {
  const location = useLocation();
  const user = useAppSelector((state) => state.auth.user);
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
  if (requiredRole && user.role !== requiredRole) return <Navigate to="/unauthorized" replace />;
  return <>{children}</>;
};

export default ProtectedRoute;
