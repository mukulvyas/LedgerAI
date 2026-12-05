# LedgerAI Screen Index

Captured from Google Stitch project **"BolBahi Voice Ledger App Main"** (`projects/9937868161033076852`).  
Untouched originals live in `design/stitch_raw/`; English-first & LedgerAI-rebranded working references live in `design/stitch/`.

| # | Screen | Working Path | Raw Path | Frontend Route / Component |
|---|---|---|---|---|
| 01 | Welcome & Login | `design/stitch/01-welcome-login/` | `design/stitch_raw/01-welcome-login/` | `/login` (`LoginScreen.tsx`) |
| 02 | Language & Shop Setup | `design/stitch/02-language-setup/` | `design/stitch_raw/02-language-setup/` | `/setup` (`LanguageSetupScreen.tsx`) |
| 03 | Home (Voice Dashboard) | `design/stitch/03-home-voice-dashboard/` | `design/stitch_raw/03-home-voice-dashboard/` | `/` (`StaffDashboardScreen.tsx` / `OwnerDashboardScreen.tsx`) |
| 04 | Live Listening | `design/stitch/04-listening/` | `design/stitch_raw/04-listening/` | `/listen` (`ListeningScreen.tsx` / overlay) |
| 05 | Confirm Entry (Bottom Sheet) | `design/stitch/05-confirm-entry-sheet/` | `design/stitch_raw/05-confirm-entry-sheet/` | `ConfirmEntrySheet.tsx` (modal/sheet on `/` & `/listen`) |
| 06 | Waiting for Owner Approval | `design/stitch/06-waiting-owner-approval/` | `design/stitch_raw/06-waiting-owner-approval/` | `/approvals/waiting/:proposalId` (`WaitingApprovalScreen.tsx`) |
| 07 | Owner Approval | `design/stitch/07-owner-approval/` | `design/stitch_raw/07-owner-approval/` | `/approvals/:approvalId` (`OwnerApprovalScreen.tsx`) |
| 08 | Entry Saved (Success) | `design/stitch/08-success-entry-saved/` | `design/stitch_raw/08-success-entry-saved/` | `/success/:txnId` (`SuccessEntryScreen.tsx`) |
| 09 | What Happened (Activity Timeline) | `design/stitch/09-activity-timeline/` | `design/stitch_raw/09-activity-timeline/` | `/timeline/:sessionId` (`ActivityTimelineScreen.tsx`) |
| 10 | Ledger | `design/stitch/10-ledger/` | `design/stitch_raw/10-ledger/` | `/ledger` (`LedgerScreen.tsx`) |
| 11 | Stock | `design/stitch/11-stock/` | `design/stitch_raw/11-stock/` | `/stock` (`StockScreen.tsx`) |
| 12 | More / Settings | `design/stitch/12-more-settings/` | `design/stitch_raw/12-more-settings/` | `/more` (`SettingsScreen.tsx`) |
| 13 | Customer Ledger Detail | `design/stitch/13-customer-ledger-detail/` | `design/stitch_raw/13-customer-ledger-detail/` | `/ledger/:partyId` (`CustomerDetailScreen.tsx`) |
| 14 | Payment Received | `design/stitch/14-payment-received/` | `design/stitch_raw/14-payment-received/` | `/ledger/:partyId/payment` (`PaymentReceivedSheet.tsx`) |
| 15 | Payment Receipt | `design/stitch/15-payment-receipt/` | `design/stitch_raw/15-payment-receipt/` | `/receipt/:txnId` (`PaymentReceiptScreen.tsx`) |
| 16 | Thermal Receipt & PDF Print Preview | `design/stitch/16-thermal-parcha-pdf/` | `design/stitch_raw/16-thermal-parcha-pdf/` | `/receipt/:txnId/print` (`ThermalPrintPreviewScreen.tsx`) |
| 17 | Customer Ledger Detail (Updated) | `design/stitch/17-customer-ledger-detail-updated/` | `design/stitch_raw/17-customer-ledger-detail-updated/` | `/ledger/:partyId` (`CustomerDetailScreen.tsx` post-payment state) |
| 18 | Account Statement PDF | `design/stitch/18-account-statement-pdf/` | `design/stitch_raw/18-account-statement-pdf/` | `/ledger/:partyId/statement` (`StatementPdfScreen.tsx`) |
| 19 | WhatsApp Share Confirmation | `design/stitch/19-whatsapp-share-confirmation/` | `design/stitch_raw/19-whatsapp-share-confirmation/` | `/ledger/:partyId/share` (`WhatsAppShareSheet` in `WhatsAppShareScreens.tsx`) |
| 20 | WhatsApp Share Success | `design/stitch/20-whatsapp-share-success/` | `design/stitch_raw/20-whatsapp-share-success/` | `/ledger/:partyId/share/success` (`WhatsAppShareSuccessScreen` in `WhatsAppShareScreens.tsx`) |
| 21 | Owner Command Center | `design/stitch/21-owner-command-center/` | `design/stitch_raw/21-owner-command-center/` | `/owner` (`OwnerDashboardScreen.tsx`) |
| 22 | Staff Counter Voice Dashboard | `design/stitch/22-staff-counter-voice-dashboard/` | `design/stitch_raw/22-staff-counter-voice-dashboard/` | `/staff` (`StaffDashboardScreen.tsx`) |
