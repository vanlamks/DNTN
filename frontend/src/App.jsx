import { BrowserRouter, Routes, Route } from 'react-router-dom'
import DashboardLayout from './layouts/DashboardLayout.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Segmentation from './pages/Segmentation.jsx'
import RiskPrediction from './pages/RiskPrediction.jsx'
import Scenario from './pages/Scenario.jsx'
import Explainability from './pages/Explainability.jsx'
import Account from './pages/Account.jsx'
import History from './pages/History.jsx'
import ModelMonitoring from './pages/ModelMonitoring.jsx'
import OperationsDashboard from './pages/OperationsDashboard.jsx'
import AuditLog from './pages/AuditLog.jsx'
import UserManagement from './pages/UserManagement.jsx'
import CustomerLookup from './pages/CustomerLookup.jsx'
import ForgotPassword from './pages/ForgotPassword.jsx'
import ResetPassword from './pages/ResetPassword.jsx'
import { PredictionProvider } from './context/PredictionContext.jsx'
import { LanguageProvider } from './context/LanguageContext.jsx'
import { AuthProvider } from './auth/AuthContext.jsx'
import ProtectedRoute from './auth/ProtectedRoute.jsx'

export default function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
      <PredictionProvider>
        <BrowserRouter>
          <DashboardLayout>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/segmentation" element={<ProtectedRoute permission="ANALYTICS_VIEW"><Segmentation /></ProtectedRoute>} />
              <Route path="/predict" element={<RiskPrediction />} />
              <Route path="/scenario" element={<Scenario />} />
              <Route path="/explain" element={<ProtectedRoute permission="ANALYTICS_VIEW"><Explainability /></ProtectedRoute>} />
              <Route path="/account" element={<Account />} />
              <Route path="/forgot-password" element={<ForgotPassword />} />
              <Route path="/reset-password" element={<ResetPassword />} />
              <Route path="/history" element={<ProtectedRoute><History /></ProtectedRoute>} />
              <Route path="/models" element={<ProtectedRoute permission="MODEL_COMPARE_VIEW"><ModelMonitoring /></ProtectedRoute>} />
              <Route path="/operations" element={<ProtectedRoute permission="ANALYTICS_VIEW"><OperationsDashboard /></ProtectedRoute>} />
              <Route path="/customers" element={<ProtectedRoute permission="CUSTOMER_READ" staffOnly><CustomerLookup /></ProtectedRoute>} />
              <Route path="/users" element={<ProtectedRoute role="ADMIN"><UserManagement /></ProtectedRoute>} />
              <Route path="/audit" element={<ProtectedRoute role="ADMIN"><AuditLog /></ProtectedRoute>} />
            </Routes>
          </DashboardLayout>
        </BrowserRouter>
      </PredictionProvider>
      </AuthProvider>
    </LanguageProvider>
  )
}
