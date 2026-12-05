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

const RoleHomeRouter: React.FC = () => {
  const { user } = useApp();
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
          <Route path="/staff" element={<StaffDashboardScreen />} />
          <Route path="/owner" element={<OwnerDashboardScreen />} />
          <Route path="/owner/approvals" element={<OwnerApprovalsHubScreen />} />
          <Route path="/listen" element={<ListeningScreen />} />
          <Route path="/approvals/waiting/:proposalId" element={<WaitingApprovalScreen />} />
          <Route path="/approvals/:approvalId" element={<OwnerApprovalScreen />} />
          <Route path="/success/:txnId" element={<SuccessEntryScreen />} />
          <Route path="/timeline/:sessionId" element={<ActivityTimelineScreen />} />
          <Route path="/ledger" element={<LedgerScreen />} />
          <Route path="/ledger/:partyId" element={<CustomerDetailScreen />} />
          <Route path="/ledger/:partyId/payment" element={<PaymentReceivedSheet />} />
          <Route path="/ledger/:partyId/statement" element={<StatementPdfScreen />} />
          <Route path="/ledger/:partyId/share" element={<WhatsAppShareSheet />} />
          <Route path="/ledger/:partyId/share/success" element={<WhatsAppShareSuccessScreen />} />
          <Route path="/receipt/:txnId" element={<PaymentReceiptScreen />} />
          <Route path="/receipt/:txnId/print" element={<ThermalPrintPreviewScreen />} />
          <Route path="/stock" element={<StockScreen />} />
          <Route path="/more" element={<SettingsScreen />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
};

export default App;
