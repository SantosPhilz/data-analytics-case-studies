# Synthetic farm survey: stratified sampling without replacement. Base R only.
set.seed(4127)
strata <- data.frame(region = c("North","Central","South"), N = c(3000,2100,900),
                     n = c(140,160,150), baseline = c(-1.3,-1.0,-0.75))
make_sample <- function(h) {
  N <- strata$N[h]; n <- strata$n[h]
  training <- rbinom(N, 1, c(.23,.41,.62)[h])
  herd <- round(exp(rnorm(N, 2.4, .55)))
  adoption <- rbinom(N, 1, plogis(strata$baseline[h] + .65*training + .32*log(herd/10)))
  i <- sample.int(N, n)
  data.frame(region=strata$region[h], farm_id=paste0(h,"-",i), N=N, n=n,
             weight=N/n, training=training[i], herd=herd[i], adoption=adoption[i])
}
d <- do.call(rbind, lapply(seq_len(nrow(strata)), make_sample))
stopifnot(!anyDuplicated(d$farm_id), sum(d$weight)==sum(strata$N))
group <- split(d, d$region)
variance_total <- function(z, g) {
  covariance <- lapply(unique(g), function(h) {
    ix <- which(g==h)
    N <- unique(d$N[ix]); n <- length(ix)
    N^2 * (1-n/N) * cov(z[ix,,drop=FALSE]) / n
  })
  Reduce("+",covariance)
}
estimate <- sum(d$weight*d$adoption)/sum(d$weight)
se <- sqrt(variance_total(matrix(d$adoption,ncol=1), d$region)[1,1])/sum(d$weight)
ci <- pmax(0,pmin(1,estimate + c(-1,1)*qnorm(.975)*se))
rates <- data.frame(region=names(group), sample_size=sapply(group,nrow),
  population=sapply(group,function(x) unique(x$N)),
  rate=sapply(group,function(x) mean(x$adoption)),
  se=sapply(group,function(x) sqrt((1-nrow(x)/unique(x$N))*var(x$adoption)/nrow(x))))
rates$lower <- pmax(0,rates$rate-qnorm(.975)*rates$se)
rates$upper <- pmin(1,rates$rate+qnorm(.975)*rates$se)
d$region <- relevel(factor(d$region), "North")
fit <- glm(adoption ~ training + log(herd/10) + region, data=d,
           family=quasibinomial(), weights=weight/mean(weight))
# Linearize weighted logistic score around the fitted coefficients.
X <- model.matrix(fit)
p <- fitted(fit)
bread <- solve(crossprod(X, X * (d$weight*p*(1-p))))
meat <- variance_total(X * (d$adoption-p), d$region)
b <- coef(fit); ses <- sqrt(diag(bread %*% meat %*% bread))
coef_table <- data.frame(term=names(b), log_odds=unname(b), design_se=unname(ses),
                         odds_ratio=unname(exp(b)), lower=unname(exp(b-qnorm(.975)*ses)),
                         upper=unname(exp(b+qnorm(.975)*ses)))
stopifnot(fit$converged, all(is.finite(ses)), all(ses>0))
out <- Sys.getenv("SURVEY_OUTPUT","outputs")
dir.create(out, recursive=TRUE, showWarnings=FALSE)
write.csv(d,file.path(out,"synthetic_sample.csv"),row.names=FALSE)
write.csv(rates,file.path(out,"regional_rates.csv"),row.names=FALSE)
write.csv(data.frame(weighted=estimate,unweighted=mean(d$adoption),se=se,lower=ci[1],upper=ci[2]),
          file.path(out,"overall.csv"),row.names=FALSE)
write.csv(coef_table,file.path(out,"logistic_model.csv"),row.names=FALSE)
# Draw a portable, dependency-free SVG.
x <- c(190,340,490); y <- function(v) 242-190*v
svg_lines <- c('<svg xmlns="http://www.w3.org/2000/svg" width="650" height="305" viewBox="0 0 650 305" role="img" aria-labelledby="title desc">',
 '<title id="title">Synthetic survey: regional adoption</title><desc id="desc">Regional estimates with 95% intervals. The dashed line marks the overall weighted estimate.</desc>',
 '<rect width="650" height="305" fill="white"/>',
 '<g font-family="sans-serif" font-size="15" fill="#203545">',
 '<text x="50" y="27" font-size="19">Synthetic survey: regional adoption</text>')
for (v in seq(0,1,.25)) svg_lines <- c(svg_lines,
 sprintf('<path d="M75 %g H575" stroke="#dedede"/><text x="29" y="%g">%g%%</text>',y(v),y(v)+5,100*v))
svg_lines <- c(svg_lines,sprintf('<path d="M75 %g H575" stroke="#555" stroke-dasharray="6,4"/>',y(estimate)))
for (i in seq_len(nrow(rates))) svg_lines <- c(svg_lines,
 sprintf('<path d="M%g %g V%g" stroke="#136a77" stroke-width="3"/><circle cx="%g" cy="%g" r="5" fill="#136a77"/><text x="%g" y="269" text-anchor="middle">%s</text>',x[i],y(rates$lower[i]),y(rates$upper[i]),x[i],y(rates$rate[i]),x[i],rates$region[i]))
writeLines(c(svg_lines,'<text x="75" y="291">95% design-based intervals</text></g></svg>'),file.path(out,"regional_rates.svg"))
training <- coef_table[coef_table$term=="training",]
writeLines(c("# Farm-practice adoption | Synthetic survey", "",
 "This is a fictional client brief and portfolio demonstration. No people, farms or organizations were surveyed.", "",
 sprintf("**Finding:** The design-weighted adoption estimate is %.1f%% (95%% interval %.1f–%.1f%%), compared with %.1f%% unweighted.",100*estimate,100*ci[1],100*ci[2],100*mean(d$adoption)),
 sprintf("The adjusted odds ratio for training is %.2f (95%% interval %.2f–%.2f), conditional on region and herd size. This is not a causal effect.",training$odds_ratio,training$lower,training$upper),
 "", "![Regional estimates with design-based intervals](regional_rates.svg)", "",
 "**Design:** Independent simple random sampling without replacement within each region; inverse inclusion weights, stratified variance estimation and finite-population corrections.",
 "**Limits:** Normal approximations, one simulated sample, no item or unit nonresponse, no clustering and no real-world generalization. The simulation includes an association by construction; observational analysis cannot establish a training effect.",
 "**Fictional decision:** Use these descriptive comparisons to develop questions for a real baseline survey, not to allocate funds or infer impact."),
 file.path(out,"report.md"))
