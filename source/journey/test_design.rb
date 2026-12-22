require 'yaml'
data,body=STDIN.read.split(/^---\s*$\n/).drop(1)
t=YAML.safe_load(data)
t.fetch("components").each do |name, tokens|
  tokens.each_value do |s|
    if s.start_with?("{")
       raise s unless t.dig(*s[1..-2].split('.'))
    end
  end
end
def lum(color)
  color[1..-1].scan(/../).zip([0.2126,0.7152,0.0722]).sum do |c,k|
    v=c.hex/255.0
    k*(v<=0.04045 ? v/12.92 : ((v+0.055)/1.055)**2.4)
  end
end
t.fetch("components").each do |name,props|
 lo,hi=%w[textColor backgroundColor].map{|tag|lum(t.dig(*props[tag][1..-2].split('.')))}.sort
 ratio=(hi+0.05)/(lo+0.05)
 raise name if ratio<7.5
 puts "#{name} contrast #{ratio.round(2)}"
end
# Surface pairs that can appear outside named components.
[ %w[ink paper], %w[body paper], %w[mute paper], %w[body mist], %w[ink mist] ].each do |fg,bg|
 lo,hi=[fg,bg].map { |key| lum(t.fetch('colors').fetch(key)) }.sort
 ratio=(hi+0.05)/(lo+0.05)
 raise "#{fg} on #{bg}" if ratio < 7.5
 puts "#{fg} / #{bg} contrast #{ratio.round(3)}"
end
raise if body.scan(/^## /).size!=10
puts 'Design references and sections OK'