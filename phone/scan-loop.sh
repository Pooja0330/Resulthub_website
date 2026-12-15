#!/data/data/com.termux/files/usr/bin/bash
cd ~/Resulthub_website
IDS="aai-recruitment,amu,andaman-administration,andhra-board,andhra-university,ap-police,ap-results,appsc,apsc,arunachal-psc,asrb,assam-direct,assam-rifles,atma,bel-careers,bharatresultfind-discovery,bihar-daroga,bihar-state-health-society-results-archive,bitsat,bob-careers,boi-recruitment,bseb,bsf-recruitment,bssc,cbse-previous-years-results,cbse-results-official,cgbse,cgpsc,chandigarh-administration,cisf-recruitment,coast-guard-home,coast-guard-recruitment,drdo-careers,drdo-rac,du-exam-branch,du-exam-results-archive,epfindia,esic-recruitment,gail-careers,gate,goa-psc,gpsc,gujarat-gsssb,gujarat-ojas,hp-university,hpbose-results,hppsc,hpsc,hpssc,ibps,ibps-careers,ibps-csa-xvi,ibps-po-mt,ibps-recent-updates,ibps-recruitment,ibps-rrb-xv,ibps-spl-xvi,indian-airforce-afcat,indian-army,indian-navy,irdai-careers,itbp-recruitment,jadavpur-university,jipmer,jkbose,jkpsc,jkssb,jntuh,karnataka-board,karnataka-kea,karnataka-kpsc,karnataka-results,kurukshetra-university,kurukshetra-university-results-archive,maha-rojgar,mahresult,manipur-board,merchant-navy-imu,mizoram-psc,mizoram-university,mpbse,mpesb,mppsc,mumbai-university,nabard,neet-pg,nhb,nios,ntpc-careers,nvs,odisha-results,osmania-university,patna-university,pgimer,punjab-psc,punjab-sssb,rajasthan-police,rajasthan-rssb,rajeduboard,rites-careers,rpsc,rrb-ahmedabad,rrb-ajmer,rrb-allahabad,rrb-bangalore,rrb-bbs,rrb-bhopal,rrb-bilaspur,rrb-chandigarh,rrb-chennai,rrb-gorakhpur,rrb-guwahati,rrb-jammu,rrb-kolkata,rrb-malabar,rrb-mumbai,rrb-muzaffarpur,rrb-patna,rrb-ranchi,rrb-sec,rrb-siliguri,rrc-ecr,rrc-ncr,rrc-ner,rrc-nfr,rrc-northern,rrc-secr,rrc-south-central,rrc-wcr,rrcb-central,secl-careers,sikkim-board,sikkim-psc,tamilnadu-board-official,telangana-results,territorial-army,tnmrbrecruit,tnresults,tntrb,tnusrb,tripura-board,tripura-psc,ts-eapcet,uiic-recruitment,upsssc,utkal-university,uttarakhand-psc,vyapam-cg,wb-police,wbpsc,wbpsc-results-archive,wbresults,westbengal-board-official"
DATA="checker/state.json site/data/results.json site/results.json site/data/version.json"
mkdir -p ~/phone-out
while true; do
  git fetch -q origin main && git reset -q --hard origin/main
  cp site/data/results.json ~/phone-out/base-results.json
  SOURCE_IDS="$IDS" SOURCE_TIMEOUT_SECONDS=15 SOURCE_RETRIES=2 SOURCE_WORKERS=16 SCAN_TIME_BUDGET_SECONDS=420 python checker/check.py > ~/scan.log 2>&1
  if git diff --quiet -- site/data/results.json; then
    echo "$(date) nothing new"
  else
    cp checker/state.json ~/phone-out/state.json
    cp site/data/results.json ~/phone-out/results.json
    for try in 1 2 3; do
      git fetch -q origin main && git reset -q --hard origin/main
      python ~/merge.py ~/phone-out > ~/merge.log 2>&1 && python checker/write_version.py > /dev/null 2>&1
      git add $DATA
      git diff --cached --quiet && break
      git commit -q -m "Update exam notification data (India scanner)"
      if git push -q origin HEAD:main; then echo "$(date) pushed: $(cat ~/merge.log)"; break; fi
      sleep 20
    done
  fi
  sleep 600
done
