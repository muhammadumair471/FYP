-- Synthetic only. Requires a disposable database and a test superuser.
BEGIN;
SET LOCAL search_path=dispatch,pg_catalog,public;
CREATE ROLE dispatch_probe NOLOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA dispatch TO dispatch_probe;
GRANT SELECT ON company_members,vehicles,drivers,trips,expenses,assignments,notifications TO dispatch_probe;
GRANT UPDATE ON vehicles TO dispatch_probe;

DO $test$
DECLARE
  a uuid; b uuid; u uuid; v uuid; w uuid; ca uuid; cb uuid;
  cat uuid; city1 uuid; city2 uuid; va uuid; vb uuid; da uuid; db uuid;
  l uuid; o uuid; bk uuid; t uuid; t2 uuid; j uuid; ev uuid;
  win slot := '[2030-01-01 08:00+05,2030-01-01 10:00+05)';
BEGIN
  INSERT INTO users(email,full_name,password_hash,status) VALUES ('a@example.invalid','A','fixture','active') RETURNING id INTO u;
  INSERT INTO users(email,full_name,password_hash,status) VALUES ('b@example.invalid','B','fixture','active') RETURNING id INTO v;
  INSERT INTO users(email,full_name,password_hash,status) VALUES ('c@example.invalid','C','fixture','active') RETURNING id INTO w;
  INSERT INTO user_roles(user_id,role) VALUES(u,'customer'),(u,'transporter'),(v,'transporter'),(w,'customer');
  INSERT INTO companies(name,created_by,status) VALUES('Test A',u,'active') RETURNING id INTO a;
  INSERT INTO companies(name,created_by,status) VALUES('Test B',v,'active') RETURNING id INTO b;
  INSERT INTO company_members(company_id,user_id,is_owner,is_driver,can_bid,status) VALUES(a,u,true,true,true,'active'),(b,v,true,true,true,'active');
  INSERT INTO carriers(company_id,status) VALUES(a,'active') RETURNING id INTO ca;
  INSERT INTO carriers(company_id,status) VALUES(b,'active') RETURNING id INTO cb;
  INSERT INTO vehicle_categories(label,status) VALUES('Synthetic','active') RETURNING id INTO cat;
  INSERT INTO locations(province,city,status) VALUES('Test','One','active') RETURNING id INTO city1;
  INSERT INTO locations(province,city,status) VALUES('Test','Two','active') RETURNING id INTO city2;
  INSERT INTO vehicles(company_id,category_id,registration,capacity_kg,city_id,available_dates,status)
    VALUES(a,cat,'A',5000,city1,'[2029-01-01,2031-01-01)','available') RETURNING id INTO va;
  INSERT INTO vehicles(company_id,category_id,registration,capacity_kg,city_id,available_dates,status)
    VALUES(b,cat,'B',3000,city1,'[2029-01-01,2031-01-01)','available') RETURNING id INTO vb;
  BEGIN
    UPDATE vehicles SET capacity_kg=0 WHERE id=va;
    RAISE EXCEPTION 'invalid capacity accepted';
  EXCEPTION WHEN check_violation THEN NULL; END;
  INSERT INTO drivers(company_id,user_id,license_number,status) VALUES(a,u,'AAA','available') RETURNING id INTO da;
  INSERT INTO drivers(company_id,user_id,license_number,status) VALUES(b,v,'BBB','available') RETURNING id INTO db;
  INSERT INTO loads(customer_id,pickup_id,destination_id,pickup_date,goods_type,weight_kg,category_id,status)
    VALUES(w,city1,city2,'2030-01-01','Test',4000,cat,'open') RETURNING id INTO l;
  INSERT INTO offers(load_id,carrier_id,submitted_by,revision,price_pkr,status) VALUES(l,ca,u,1,100,'submitted') RETURNING id INTO o;
  BEGIN
    INSERT INTO offers(load_id,carrier_id,submitted_by,revision,price_pkr,status) VALUES(l,ca,u,2,120,'submitted');
    RAISE EXCEPTION 'duplicate active offer';
  EXCEPTION WHEN unique_violation THEN NULL; END;
  UPDATE offers SET status='accepted' WHERE id=o;
  UPDATE loads SET status='booked' WHERE id=l;
  BEGIN
    INSERT INTO bookings(load_id,customer_id,offer_id,carrier_id,agreed_pkr,terms,status)
      VALUES(l,w,o,cb,100,'{}','confirmed');
    RAISE EXCEPTION 'wrong bidder accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL; END;
  INSERT INTO bookings(load_id,customer_id,offer_id,carrier_id,agreed_pkr,terms,status)
    VALUES(l,w,o,ca,100,'{}','confirmed') RETURNING id INTO bk;
  BEGIN
    INSERT INTO bookings(load_id,customer_id,offer_id,carrier_id,agreed_pkr,terms,status)
      VALUES(l,w,o,ca,100,'{}','confirmed');
    RAISE EXCEPTION 'duplicate booking accepted';
  EXCEPTION WHEN unique_violation THEN NULL; END;
  BEGIN
    INSERT INTO trips(company_id,booking_id,carrier_id,window_,status) VALUES(b,bk,ca,win,'planned');
    RAISE EXCEPTION 'wrong company imported booking';
  EXCEPTION WHEN foreign_key_violation THEN NULL; END;
  INSERT INTO trips(company_id,booking_id,carrier_id,window_,status) VALUES(a,bk,ca,win,'planned') RETURNING id INTO t;
  INSERT INTO internal_jobs(company_id,pickup_id,destination_id,category_id,weight_kg,goods_type,pickup_date,status)
    VALUES(a,city1,city2,cat,1000,'Test','2030-01-01','planned') RETURNING id INTO j;
  INSERT INTO trips(company_id,internal_job_id,window_,status) VALUES(a,j,win,'planned') RETURNING id INTO t2;
  BEGIN
    INSERT INTO assignments(company_id,trip_id,vehicle_id,driver_id,assigned_by,window_,status)
      VALUES(a,t,vb,da,u,win,'reserved');
    RAISE EXCEPTION 'cross-company vehicle';
  EXCEPTION WHEN foreign_key_violation THEN NULL; END;
  INSERT INTO assignments(company_id,trip_id,vehicle_id,driver_id,assigned_by,window_,status)
    VALUES(a,t,va,da,u,win,'reserved');
  BEGIN
    INSERT INTO assignments(company_id,trip_id,vehicle_id,driver_id,assigned_by,window_,status)
      VALUES(a,t2,va,da,u,win,'reserved');
    RAISE EXCEPTION 'overlap';
  EXCEPTION WHEN exclusion_violation THEN NULL; END;
  UPDATE trips SET window_='[2030-01-01 10:00+05,2030-01-01 12:00+05)' WHERE id=t2;
  INSERT INTO assignments(company_id,trip_id,vehicle_id,driver_id,assigned_by,window_,status)
    SELECT a,t2,va,da,u,window_,'reserved' FROM trips WHERE id=t2;
  INSERT INTO expenses(company_id,trip_id,submitted_by,kind,amount_pkr,incurred_on,status)
    VALUES(a,t,u,'fuel',20,'2030-01-01','pending');
  INSERT INTO outbox_events(company_id,event_type,resource_id,status) VALUES(a,'Test',t,'pending') RETURNING id INTO ev;
  BEGIN
    INSERT INTO notifications(event_id,user_id,message) VALUES(ev,v,'bad');
    RAISE EXCEPTION 'notice scope stripped';
  EXCEPTION WHEN check_violation THEN NULL; END;
  INSERT INTO notifications(company_id,event_id,user_id,message) VALUES(a,ev,u,'test');
  PERFORM set_config('dispatch.user_id',v::text,true),set_config('dispatch.company_id',b::text,true);
  PERFORM set_config('qa.a',a::text,true),set_config('qa.u',u::text,true);
  RAISE NOTICE 'PASS keys, roles, capacity, active offers, booking linkage, assignments, adjacent ranges and notice scope';
END $test$;
SET LOCAL ROLE dispatch_probe;
DO $test$
BEGIN
  IF (SELECT count(*) FROM vehicles)<>1 OR EXISTS(SELECT FROM vehicles WHERE registration='A')
    OR (SELECT count(*) FROM drivers)<>1 OR EXISTS(SELECT FROM drivers WHERE license_number='AAA')
    OR EXISTS(SELECT FROM trips) OR EXISTS(SELECT FROM expenses) OR EXISTS(SELECT FROM notifications)
    OR EXISTS(SELECT FROM assignments) THEN RAISE EXCEPTION 'tenant leak'; END IF;
  PERFORM set_config('dispatch.company_id',current_setting('qa.a'),true);
  IF EXISTS(SELECT FROM vehicles) THEN RAISE EXCEPTION 'forged workspace'; END IF;
  PERFORM set_config('dispatch.user_id',current_setting('qa.u'),true);
  IF (SELECT count(*) FROM trips)<>2 OR (SELECT count(*) FROM expenses)<>1 OR (SELECT count(*) FROM notifications)<>1
    THEN RAISE EXCEPTION 'own rows hidden'; END IF;
  UPDATE vehicles SET registration='changed';
  IF FOUND THEN RAISE EXCEPTION 'unexpected direct write'; END IF;
  PERFORM set_config('dispatch.company_id','',true);
  IF EXISTS(SELECT FROM drivers) THEN RAISE EXCEPTION 'missing scope not denied'; END IF;
  RAISE NOTICE 'PASS restricted role, own reads, cross-tenant denial, write default denial and missing context';
END $test$;
RESET ROLE;
ROLLBACK;
