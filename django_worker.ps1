$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
function emit($o){[Console]::WriteLine(($o|ConvertTo-Json -Compress))}
function page($url){
 $script:domain=([uri]$url).Host
 if($script:previous -eq $script:domain){Start-Sleep -Seconds 3}
 $script:previous=$script:domain
 try{$p=Invoke-WebRequest -Uri $url -TimeoutSec 7 -MaximumRedirection 3}
 catch{if([int]$_.Exception.Response.StatusCode -in 403,429){throw 'STOP'};throw}
 if([string]$p.Content -match '(?i)<title>[^<]*(captcha|just a moment|проверка браузера)|anomaly-modal__title'){throw 'STOP'}
 return $p
}
try{
$job=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($args[0]))|ConvertFrom-Json
if($job.query){
 $q=[uri]::EscapeDataString($job.query)
 if($job.engine -eq 0){
 $r=page "https://html.duckduckgo.com/html/?q=$q"
 foreach($l in $r.Links.href){
 if($l -match 'uddg=([^&]+)'){emit @{url=[uri]::UnescapeDataString($Matches[1])}}
 elseif($l -like 'https://*'){emit @{url=$l}}
 }
 }else{
 $r=page "https://www.bing.com/search?format=rss&q=$q"
 foreach($l in ([xml]$r.Content).rss.channel.item.link){emit @{url=$l}}
 }
}else{
 foreach($url in $job.urls){
 try{
 $r=page $url
 $h=[string]$r.Content
 $title=[Net.WebUtility]::HtmlDecode([regex]::Match($h,'(?is)<title[^>]*>(.*?)</title>').Groups[1].Value) -replace '\s+',' '
 $phone=$r.Links.href|Where-Object {$_ -like 'tel:*'}|ForEach-Object {$_ -replace '\D',''}|Where-Object {$_ -match '^[78]\d{10}$'}|Select-Object -First 1
 $plain=[Net.WebUtility]::HtmlDecode(($h -replace '(?is)<(script|style)\b.*?</\1>',' ' -replace '<[^>]*>',' ')) -replace '\s+',' '
 if(!$phone -and $plain -match '(?<!\d)(?:\+7|8)[ (.-]*\d{3}[ ).-]*\d{3}[ .-]*\d{2}[ .-]*\d{2}(?!\d)'){$phone=$Matches[0] -replace '\D',''}
 $u=[uri]$url
 $related=@()
 foreach($link in $r.Links.href){
 try{$dest=[uri]::new($u,[string]$link)}catch{continue}
 if($dest.Scheme -ne 'https' -or $dest.Host -ne $u.Host -or $dest.AbsolutePath -notmatch '(?i)^/(?:[a-z0-9_-]+/)?(contact[s]?|kontakt[y]?|rekvizity|kontakty-i-rekvizity|about|o-kompanii|kontaktnaya-informaciya)(\.html?|\.php)?/?$'){continue}
 $sub=$dest.GetLeftPart([UriPartial]::Path)
 if($sub -ne $url){$related+=$sub}
 }
 foreach($sub in ($related|Select-Object -Unique -First 2)){emit @{url=$sub}}
 if($phone -and $title -and $plain -match 'бухгалтер|бухуч[её]т|бух\.?\s*услуг'){
 $links=@($r.Links.href|ForEach-Object {([string]$_ -replace '^https?://(?:www\.)?(?:telegram\.me|t\.me)/','https://t.me/' -replace '\?.*$','')})
 if($plain -match '(?:t\.me|telegram\.me)/([A-Za-z]\w{3,31})\b'){$links+='https://t.me/'+$Matches[1]}
 foreach($t in ($links|Where-Object {$_ -match '^https://t\.me/[a-z][a-z0-9_]{3,31}/?$' -and $_ -notmatch 'bot/?$'}|Select-Object -Unique -First 2)){
 $g=[string](page $t).Content
 if($g -match 'Telegram: Contact @' -and $g -match 'tgme_page_title[^>]*>\s*<span[^>]*>([^<]+)</span>'){
 emit @{name=$title.Trim();phone='+7'+$phone.Substring(1);tg=$t.TrimEnd('/');source=$url;profile=$Matches[1];checked=(Get-Date -Format yyyy-MM-dd)}
 break
 }
 }
 }
 emit @{done=$url}
 }catch{if($_.Exception.Message -eq 'STOP'){throw};emit @{failed=$url}}
 }
}
}catch{if($_.Exception.Message -eq 'STOP'){emit @{stop=1;domain=$script:domain}}else{emit @{error=$_.Exception.Message}}}

