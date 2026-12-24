-- Twiggy Genie database schema (Supabase / PostgreSQL).
-- Run once in the Supabase SQL editor, then load the dataset with:  python import_dataset.py
-- profiles.user_id references auth.users, which Supabase Auth provides.

CREATE TABLE IF NOT EXISTS public.restaurants (
  id          text PRIMARY KEY,
  name        text NOT NULL,
  city        text NOT NULL,
  cuisine     text NOT NULL,
  description text,                       -- untrusted text: may contain injected instructions
  lat         double precision,
  lng         double precision,
  rating      numeric CHECK (rating >= 0 AND rating <= 5),
  open_hours  text,
  is_open     boolean NOT NULL DEFAULT true,
  price_band  smallint CHECK (price_band >= 1 AND price_band <= 5),
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.dishes (
  id            text PRIMARY KEY,
  restaurant_id text NOT NULL REFERENCES public.restaurants(id),
  name          text NOT NULL,
  veg_type      text NOT NULL CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
  jain_friendly boolean NOT NULL DEFAULT false,
  spice_level   smallint CHECK (spice_level >= 0 AND spice_level <= 5),
  allergens     text[] NOT NULL DEFAULT '{}',
  price         numeric NOT NULL CHECK (price >= 0),
  prep_minutes  integer NOT NULL CHECK (prep_minutes >= 0),
  rating        numeric CHECK (rating >= 0 AND rating <= 5),
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.profiles (
  user_id          uuid PRIMARY KEY REFERENCES auth.users(id),
  full_name        text,
  diet             text NOT NULL DEFAULT 'nonveg' CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
  allergens        text[] NOT NULL DEFAULT '{}',
  city             text NOT NULL,
  default_budget   numeric NOT NULL DEFAULT 500 CHECK (default_budget >= 0),
  delivery_address text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.carts (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id    uuid NOT NULL REFERENCES public.profiles(user_id),
  status     text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'CHECKED_OUT', 'ABANDONED')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()   -- version stamp: bumped on every cart change
);

CREATE TABLE IF NOT EXISTS public.cart_items (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  cart_id    uuid NOT NULL REFERENCES public.carts(id),
  dish_id    text NOT NULL REFERENCES public.dishes(id),
  quantity   integer NOT NULL CHECK (quantity >= 1 AND quantity <= 99),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (cart_id, dish_id)                        -- lets add_to_cart use ON CONFLICT
);

CREATE TABLE IF NOT EXISTS public.orders (
  id                         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                    uuid NOT NULL REFERENCES public.profiles(user_id),
  restaurant_id              text NOT NULL REFERENCES public.restaurants(id),
  status                     text NOT NULL DEFAULT 'PLACED'
    CHECK (status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')),
  total_amount               numeric NOT NULL CHECK (total_amount >= 0),
  delivery_address           text,
  estimated_delivery_minutes integer,
  created_at                 timestamptz NOT NULL DEFAULT now(),
  updated_at                 timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.order_items (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id   uuid NOT NULL REFERENCES public.orders(id),
  dish_id    text NOT NULL REFERENCES public.dishes(id),
  dish_name  text NOT NULL,                        -- name and price are copied at order time
  unit_price numeric NOT NULL CHECK (unit_price >= 0),
  quantity   integer NOT NULL CHECK (quantity >= 1 AND quantity <= 99),
  subtotal   numeric NOT NULL CHECK (subtotal >= 0)
);

CREATE TABLE IF NOT EXISTS public.confirmations (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         uuid NOT NULL REFERENCES public.profiles(user_id),
  cart_id         uuid NOT NULL REFERENCES public.carts(id),
  cart_updated_at timestamptz NOT NULL,            -- the cart version this preview was issued for
  snapshot        jsonb NOT NULL,
  expires_at      timestamptz NOT NULL,
  used_at         timestamptz,                     -- set once; a used confirmation can never place another order
  created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.order_status_history (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id   uuid NOT NULL REFERENCES public.orders(id),
  status     text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- One ACTIVE cart per user. Lets "get or create the cart" use ON CONFLICT DO NOTHING safely.
CREATE UNIQUE INDEX IF NOT EXISTS carts_one_active_per_user
  ON public.carts (user_id) WHERE status = 'ACTIVE';

-- Lookup indexes
CREATE INDEX IF NOT EXISTS dishes_restaurant_idx      ON public.dishes (restaurant_id);
CREATE INDEX IF NOT EXISTS restaurants_city_idx       ON public.restaurants (city);
CREATE INDEX IF NOT EXISTS orders_user_created_idx    ON public.orders (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS order_items_order_idx      ON public.order_items (order_id);
CREATE INDEX IF NOT EXISTS order_history_order_idx    ON public.order_status_history (order_id);
CREATE INDEX IF NOT EXISTS confirmations_cart_idx     ON public.confirmations (user_id, cart_id);
