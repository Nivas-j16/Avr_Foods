# AVR Foods ERP: user guide

This guide is for AVR Foods staff. It explains how to do each everyday task. You only see the menu items your
role allows; if something is missing, ask your administrator.

## Signing in

- Sign in with your **email** and password.
- **Email code:** on the sign-in page choose **Email code**, enter your email, and type the 6-digit code you receive.
- **Forgot password:** click **Forgot password?**, enter your email, then enter the code and a new password.
  Resetting your password signs you out everywhere else.

**New staff:** there is no sign-up page. Ask an administrator to add you under **Users → Add user**. They give you
your email and password; you can change the password any time with **Forgot password?**.

## Setting up (administrators, once)

1. **Settings:** company name, GSTIN, **state**, address, bank details, invoice prefix and logo.
   The state matters: customers in the same state are billed CGST + SGST, others IGST.
2. **Products:** add each product with its **HSN code**, GST rate, selling price and **shelf life in days**.
3. **Customers:** add each customer with GSTIN, state, billing address and delivery addresses. On the customer's
   page you can set **customer-specific prices**, which are used automatically on their orders and invoices.
4. **Suppliers** and **Raw materials** (rice, urad dal, fenugreek, salt, packaging).
5. **Production → Recipes:** for each product, how much of each raw material one unit needs
   (for example 0.6 KG rice and 0.2 KG urad dal per 1 KG of idli batter).
6. **Users:** click **Add user** to give staff an account (name, email, password). Deactivate anyone who should no longer have access.

## The daily flow

### 1. Bring raw materials into stock (Inventory)

There is no purchase module. When rice, urad dal or packaging arrives, go to **Inventory → Stock adjustment**,
choose **Raw material**, the material and warehouse, and enter the quantity received as a **positive** number
(for example 50 for 50 KG). Add the supplier and bill number in the notes. Stock goes up immediately and the
entry appears in the stock movement history.

### 2. Take customer orders (Orders)

1. **Orders → New order:** choose the customer and products. Prices fill in from the customer's price list.
2. Save as draft, check it, then **Confirm order**.

### 3. Make the batter (Production)

1. **Production → Plans → New plan:** product, quantity and date. The plan shows whether there is enough raw
   material.
2. **New batch for this plan**, then on the batch page:
   1. **Start batch:** blocked if raw material is short.
   2. **Record consumption:** change any quantity that differed from the recipe. Stock is deducted.
   3. **Record output:** actual quantity made and any wastage.
   4. **Quality check:** Pass or Reject. A rejected batch never reaches stock.
   5. **Complete:** the batter is added to finished stock with its expiry date.

### 4. Dispatch (Dispatch)

1. **Dispatch → New dispatch:** choose the customer and their order, enter quantities, vehicle and driver.
   The system picks the batches that expire first. Expired stock is never sent.
2. **Dispatch vehicle** when it leaves. Print the **Delivery challan** for the driver.
3. When delivered, enter who received it and click **Confirm delivered**. If it could not be delivered, use
   **Mark failed**, and **Record return** when the goods come back.

### 5. Invoice (Billing)

1. **Billing → New invoice:** choose the customer and the order. It bills what has been dispatched and not yet
   invoiced. You can also make a direct invoice without an order.
2. Check the draft and the preview, then **Finalize**. The invoice gets its number (e.g. `AVR/2026-27/0001`)
   and can no longer be changed.
3. **Open PDF** to print it, or **Send email** to email the PDF to the customer. The address comes from the
   customer's record, and you can change it, add a Cc and a short message. Each email sent is listed on the
   invoice under **Emails sent**. Only finalised invoices can be emailed.
4. If a finalised invoice is wrong, **Cancel** it with a reason and issue a new one. Cancelled invoices are kept.

### 6. Record payments (Payments)

The system does not take online payments. When a customer pays by cash, UPI, bank transfer or cheque:

1. **Payments → Record payment:** customer, amount, date, method and reference (UTR or cheque number).
2. Enter how much goes to each invoice, or click **Apply oldest first**. Any amount left over stays as an advance.
3. If a cheque bounces, open the payment and **Void** it with the reason. The invoices become unpaid again.

**Customer ledger** shows each customer's invoices, payments and running balance. **Supplier payments** records
payments made to suppliers and shows the total paid to each one.

## Stock (Inventory)

- **Inventory** shows raw materials and finished batches, with alerts for low stock and batches expiring within
  7 days.
- **Adjust or transfer:** correct a count, record wastage or damage, or move stock between warehouses.
- **Stock movements** lists every change and who made it.

## Attendance (People)

1. **Employees:** add each worker. Deleting someone with attendance archives them instead, so old months stay correct.
2. **Attendance:** choose the month. Click a day to cycle **P** Present, **A** Absent, **H** Half day, **L** Leave,
   **HO** Holiday, **WO** Week off. **Mark unmarked as present** fills a day in one click.
3. At month end, check the totals, click **Lock month**, and **Excel** or **PDF** to export.

## Reports

**Reports** has sales, production, inventory and finance reports, including outstanding invoices,
customer ledgers and the GST summary. Choose dates and filters, **Run report**, then **Excel**, **PDF** or **Print**.

## Status meanings

| Where | Status | Meaning |
|---|---|---|
| Invoice | Unpaid / Partially Paid / Paid | Based on payments recorded |
| Invoice | Overdue | Not fully paid after the due date (from the customer's payment terms) |
| Order | Ready for Dispatch | Part of the order has been dispatched |
| Batch | Quality Check | Output recorded; waiting for QC before it can be sold |
| Dispatch | Pending / Ready | Stock is set aside for it but still in the warehouse |
