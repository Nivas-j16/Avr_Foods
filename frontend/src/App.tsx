import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Toaster } from './components/ui'
import { Layout, ProtectedRoute } from './components/Layout'
import { Dashboard } from './pages/Dashboard'
import { ForgotPassword } from './pages/ForgotPassword'
import { Login } from './pages/Login'
import { ResetPassword } from './pages/ResetPassword'
import { SignUp } from './pages/SignUp'
import { CustomerDetail } from './pages/customers/CustomerDetail'
import { CustomerForm } from './pages/customers/CustomerForm'
import { CustomerList } from './pages/customers/CustomerList'
import { OrderDetail } from './pages/orders/OrderDetail'
import { OrderForm } from './pages/orders/OrderForm'
import { OrderList } from './pages/orders/OrderList'
import { PurchaseDetail } from './pages/purchases/PurchaseDetail'
import { PurchaseForm } from './pages/purchases/PurchaseForm'
import { PurchaseList } from './pages/purchases/PurchaseList'
import { RawMaterialForm, RawMaterialList } from './pages/raw-materials/RawMaterialPages'
import { ProductDetail } from './pages/products/ProductDetail'
import { ProductForm } from './pages/products/ProductForm'
import { ProductList } from './pages/products/ProductList'
import { SupplierDetail } from './pages/suppliers/SupplierDetail'
import { SupplierForm } from './pages/suppliers/SupplierForm'
import { SupplierList } from './pages/suppliers/SupplierList'
import { UserList } from './pages/users/UserList'
import { ProductionDashboard } from './pages/production/ProductionDashboard'
import { PlanList, PlanDetail, PlanFormPage } from './pages/production/PlanPages'
import { BatchDetail, BatchForm } from './pages/production/BatchPages'
import { RecipePage } from './pages/production/RecipePage'
import { StockAdjust, StockMovements, StockOverview } from './pages/inventory/InventoryPages'
import { DispatchList } from './pages/dispatch/DispatchList'
import { DispatchForm } from './pages/dispatch/DispatchForm'
import { DispatchDetail } from './pages/dispatch/DispatchDetail'
import { Challan } from './pages/dispatch/Challan'
import { InvoiceList } from './pages/billing/InvoiceList'
import { NewInvoice } from './pages/billing/NewInvoice'
import { InvoiceDetail } from './pages/billing/InvoiceDetail'
import { CompanySettingsPage } from './pages/settings/CompanySettingsPage'
import { CustomerLedgerPage, PaymentDetail, PaymentList, RecordPayment, SupplierPaymentsPage } from './pages/payments/PaymentPages'
import { ReportsPage } from './pages/reports/ReportsPage'
import { AttendancePage, EmployeeList } from './pages/employees/EmployeePages'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/signup" element={<SignUp />} />

        <Route element={<ProtectedRoute />}>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />

            <Route path="products" element={<ProductList />} />
            <Route path="products/new" element={<ProductForm />} />
            <Route path="products/:id" element={<ProductDetail />} />
            <Route path="products/:id/edit" element={<ProductForm />} />

            <Route path="customers" element={<CustomerList />} />
            <Route path="customers/new" element={<CustomerForm />} />
            <Route path="customers/:id" element={<CustomerDetail />} />
            <Route path="customers/:id/edit" element={<CustomerForm />} />

            <Route path="suppliers" element={<SupplierList />} />
            <Route path="suppliers/new" element={<SupplierForm />} />
            <Route path="suppliers/:id" element={<SupplierDetail />} />
            <Route path="suppliers/:id/edit" element={<SupplierForm />} />

            <Route path="raw-materials" element={<RawMaterialList />} />
            <Route path="raw-materials/new" element={<RawMaterialForm />} />
            <Route path="raw-materials/:id/edit" element={<RawMaterialForm />} />

            <Route path="orders" element={<OrderList />} />
            <Route path="orders/new" element={<OrderForm />} />
            <Route path="orders/:id" element={<OrderDetail />} />
            <Route path="orders/:id/edit" element={<OrderForm />} />

            <Route path="purchases" element={<PurchaseList />} />
            <Route path="purchases/new" element={<PurchaseForm />} />
            <Route path="purchases/:id" element={<PurchaseDetail />} />
            <Route path="purchases/:id/edit" element={<PurchaseForm />} />

            <Route path="production" element={<ProductionDashboard />} />
            <Route path="production/plans" element={<PlanList />} />
            <Route path="production/plans/new" element={<PlanFormPage />} />
            <Route path="production/plans/:id" element={<PlanDetail />} />
            <Route path="production/batches/new" element={<BatchForm />} />
            <Route path="production/batches/:id" element={<BatchDetail />} />
            <Route path="production/recipes" element={<RecipePage />} />

            <Route path="dispatch" element={<DispatchList />} />
            <Route path="dispatch/new" element={<DispatchForm />} />
            <Route path="dispatch/:id" element={<DispatchDetail />} />
            <Route path="dispatch/:id/challan" element={<Challan />} />

            <Route path="inventory" element={<StockOverview />} />
            <Route path="inventory/movements" element={<StockMovements />} />
            <Route path="inventory/adjust" element={<StockAdjust />} />

            <Route path="employees" element={<EmployeeList />} />
            <Route path="attendance" element={<AttendancePage />} />

            <Route path="users" element={<UserList />} />

            <Route path="billing" element={<InvoiceList />} />
            <Route path="billing/new" element={<NewInvoice />} />
            <Route path="billing/:id" element={<InvoiceDetail />} />
            <Route path="payments" element={<PaymentList />} />
            <Route path="payments/new" element={<RecordPayment />} />
            <Route path="payments/ledger" element={<CustomerLedgerPage />} />
            <Route path="payments/suppliers" element={<SupplierPaymentsPage />} />
            <Route path="payments/:id" element={<PaymentDetail />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="settings" element={<CompanySettingsPage />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <Toaster />
    </BrowserRouter>
  )
}
