            let jac = if std::env::var_os("C4AC_HYBRID").is_some(){
                let (pg,pj)=context.c4ac_photo(x,dt)?;
                let ng=context.c4ac_nonphoto(&rhs,dt);
                let full=[dt*rhs.fraction_dt[0],dt*rhs.fraction_dt[1],dt*rhs.fraction_dt[2],dt*rhs.w_dt_erg_per_h_s/c.ev_erg];
                let parity=(0..4).map(|i|(pg[i]+ng[i]-full[i]).abs()/(pg[i].abs()+ng[i].abs()+full[i].abs()).max(1e-300)).fold(0.,f64::max);
                if !(parity<=2e-12){return Err(err("C4AC_SOURCE_PARTITION"));}
                let nr=context.c4ac_nonphoto_residual(x,dt,&rhs)?;
                let cc=context.clone();
                let nj=jacobian_columns(&self.transport.shared_pool(),self.config.parallel_jacobian_columns,x,nr,counter,self.config.max_rhs,
                    move |unknown|{let (_,_,r)=cc.evaluate(unknown,dt)?;cc.c4ac_nonphoto_residual(unknown,dt,&r)})?;
                let j=std::array::from_fn(|i|std::array::from_fn(|k|nj[i][k]-pj[i][k]));
                let mut line=format!("C4AC_NEWTON,{:.17e},{:.17e},{:.17e},{:.17e},{},{}",old.a,dt,parity,norm,*counter,score);
                for v in x.into_iter().chain(pg).chain(ng).chain(pj.into_iter().flatten()).chain(nj.into_iter().flatten()).chain(j.into_iter().flatten()){line.push_str(&format!(",{v:.17e}"));}
                eprintln!("{line}");j
            }else{
                let columns_context=context.clone();
                jacobian_columns(&self.transport.shared_pool(),self.config.parallel_jacobian_columns,x,residual,counter,self.config.max_rhs,
                    move |unknown|columns_context.evaluate(unknown,dt).map(|v|v.0))?
            };
