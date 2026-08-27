# Publish DD Fashions

1. Create a free account at https://render.com.
2. Push the `D:\DD_Fashions` project to a GitHub repository.
3. In Render, choose **New +** and **Blueprint**.
4. Select the repository and deploy `render.yaml`.
5. Set these prompted environment values:
   - `DD_FASHIONS_OWNER_USERNAME`: `Rakesh`
   - `DD_FASHIONS_OWNER_PASSWORD`: `Durga@1234`
6. Wait for the deployment to finish. Render will provide a public `https://...onrender.com` link.

The Render disk keeps the two databases separate and persistent:

- `/var/data/dd_fashions.db` stores products, customers, and purchases.
- `/var/data/dd_fashions_auth.db` stores login and OTP records.

The customer site is the root URL. The private owner login is `/owner-login` and the owner dashboard is `/admin`.