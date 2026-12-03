"""Apply threshold-class-positive reconstruction to pinned REI receiver_cells.rs."""
import sys
from pathlib import Path
path=Path(sys.argv[1])/'rust/rei_integrated/src/receiver_cells.rs'
source=path.read_text()
start=source.index('                        let x: Vec<_> = idx.iter().map')
end=source.index('                    }\n                    let nn',start)
new='''                        // Reconstruct each old-time physical continuum class independently.
                        // A changing quadrature must not redistribute stock across HI/HeI/HeII edges.
                        for class in 0..CUT.len()-1 {
                            let within = |node: f64| {
                                let energy = node*d0;
                                energy >= CUT[class] && energy < CUT[class+1]
                            };
                            let selected: Vec<_> = idx.iter().copied()
                                .filter(|&i| within(q[i].0)).collect();
                            let mut mass=0.;
                            let mut moment=0.;
                            for &(node, _, count) in prev {
                                if count > 0. && within(node) {
                                    mass += count;
                                    moment += count*node;
                                }
                            }
                            if mass == 0. { continue; }
                            let center = moment/mass;
                            let x: Vec<_> = selected.iter().map(|&i| (q[i].0-lo)/(hi-lo)).collect();
                            let weights: Vec<_> = selected.iter().map(|&i| q[i].1/(hi-lo)).collect();
                            match project_mass(&x,&weights,mass,(center-lo)/(hi-lo)) {
                                Ok(v) => for (&i, count) in selected.iter().zip(v) {
                                    vals[i] = count;
                                },
                                Err(_) => {
                                    // A positive point population preserves both moments at hull edges.
                                    q.push((center,0.));
                                    vals.push(mass);
                                    fallback += 1;
                                }
                            }
                        }
'''
path.write_text(source[:start]+new+source[end:])
