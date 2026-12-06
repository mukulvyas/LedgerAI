import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider, useApp } from "../state/AppContext";
import { OwnerApprovalScreen, WaitingApprovalScreen } from "../screens/ApprovalScreens";
import { OwnerApprovalsHubScreen } from "../screens/OwnerApprovalsHubScreen";
import { LanguageSetupScreen } from "../screens/LanguageSetupScreen";
import {
  CustomerDetailScreen,
  LedgerScreen,
  PaymentReceiptScreen,
  PaymentReceivedSheet,
  StatementPdfScreen,
  ThermalPrintPreviewScreen,
} from "../screens/LedgerAndCustomerScreens";
import {
  WhatsAppShareSheet,
  WhatsAppShareSuccessScreen,
} from "../screens/WhatsAppShareScreens";
import { ListeningScreen } from "../screens/ListeningScreen";
import { LoginScreen } from "../screens/LoginScreen";
import { OwnerDashboardScreen } from "../screens/OwnerDashboardScreen";
import { StaffDashboardScreen } from "../screens/StaffDashboardScreen";
import { SettingsScreen, StockScreen } from "../screens/StockAndSettingsScreens";
import { ActivityTimelineScreen, SuccessEntryScreen } from "../screens/SuccessAndTimelineScreens";

const RequireAuth: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { token } = useApp();
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
};

const RoleHomeRouter: React.FC = () => {
  const { token, user } = useApp();
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return user?.role === "owner" ? <OwnerDashboardScreen /> : <StaffDashboardScreen />;
};

export const App: React.FC = () => {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginScreen />} />
          <Route path="/setup" element={<LanguageSetupScreen />} />
          <Route path="/" element={<RoleHomeRouter />} />
          <Route path="/staff" element={<RequireAuth><StaffDashboardScreen /></RequireAuth>} />
          <Route path="/owner" element={<RequireAuth><OwnerDashboardScreen /></RequireAuth>} />
          <Route path="/owner/approvals" element={<RequireAuth><OwnerApprovalsHubScreen /></RequireAuth>} />
          <Route path="/listen" element={<RequireAuth><ListeningScreen /></RequireAuth>} />
          <Route path="/approvals/waiting/:proposalId" element={<RequireAuth><WaitingApprovalScreen /></RequireAuth>} />
          <Route path="/approvals/:approvalId" element={<RequireAuth><OwnerApprovalScreen /></RequireAuth>} />
          <Route path="/success/:txnId" element={<RequireAuth><SuccessEntryScreen /></RequireAuth>} />
          <Route path="/timeline/:sessionId" element={<RequireAuth><ActivityTimelineScreen /></RequireAuth>} />
          <Route path="/ledger" element={<RequireAuth><LedgerScreen /></RequireAuth>} />
          <Route path="/ledger/:partyId" element={<RequireAuth><CustomerDetailScreen /></RequireAuth>} />
          <Route path="/ledger/:partyId/payment" element={<RequireAuth><PaymentReceivedSheet /></RequireAuth>} />
          <Route path="/ledger/:partyId/statement" element={<RequireAuth><StatementPdfScreen /></RequireAuth>} />
          <Route path="/ledger/:partyId/share" element={<RequireAuth><WhatsAppShareSheet /></RequireAuth>} />
          <Route path="/ledger/:partyId/share/success" element={<RequireAuth><WhatsAppShareSuccessScreen /></RequireAuth>} />
          <Route path="/receipt/:txnId" element={<RequireAuth><PaymentReceiptScreen /></RequireAuth>} />
          <Route path="/receipt/:txnId/print" element={<RequireAuth><ThermalPrintPreviewScreen /></RequireAuth>} />
          <Route path="/stock" element={<RequireAuth><StockScreen /></RequireAuth>} />
          <Route path="/more" element={<RequireAuth><SettingsScreen /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
};

export default App;
