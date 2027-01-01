#!/bin/sh
# The firewall rule of the factory: what a cell may reach on this Mac, and nothing else.
#
#   sh install.sh --print rules      show the rule      (no administrator rights)
#   sh install.sh --print loader     show what loads it
#   sh install.sh --print service    show the service that runs the loader
#   sudo sh install.sh               install or renew
#   sudo sh install.sh --remove      remove everything again
#   sudo sh install.sh --counters    show which rules have met packets so far
#
# It creates four files, and changes none that is there already:
#   /etc/factory-cells/rules.conf, /etc/factory-cells/load.sh
#   /Library/LaunchDaemons/local.factory-cells.firewall.plist
#   /var/run/factory-cells.token
# The copies belong to root, so that nobody without rights can change what root runs.
# The service loads the rule at each start of the Mac and again every minute, because
# a restart and some system services empty the packet filter.
#
# Another program may have rules of its own for the same bridges. Ours come first, and
# decide only about the packets named here. All others go on to the rules after ours.
#
# What it does to other programs. It looks only at packets that virtual machines send to
# this Mac over bridge100 to bridge163. Other containers on those bridges keep working,
# with these exceptions:
#   - a machine that asks for its address with DHCP gets none
#   - IPv6 does not work, except to find neighbours
#   - nobody but a cell reaches the addresses of the factory's networks
# A cell can forge its sender, so the rule cannot tell such packets from those of a cell.
set -eu

PATH="/usr/bin:/bin:/usr/sbin:/sbin"
FOLDER="/etc/factory-cells"
LABEL="local.factory-cells.firewall"
SERVICE_FILE="/Library/LaunchDaemons/local.factory-cells.firewall.plist"
TOKEN_FILE="/var/run/factory-cells.token"
# Apple's own rules call everything below com.apple/, in the order of the names.
ANCHOR="com.apple/000.factory-cells"

# The same numbers as in control_plane/cells/policy.json. A test compares them.
FIRST_BRIDGE=100
LAST_BRIDGE=163
CELLS="10.213.0.0/16"
CELLS_V6="fd7c:2665:c1d5::/48"
GATEWAY=18401
BROKER=18402
NAMES=18403
NEIGHBOURS="factory-neighbours"

# The first rule with "quick" that fits a packet decides. "(bridge100)" is the address that the bridge
# has at that moment, and "(bridge100:network)" its network. Without one, nothing passes.
# For IPv6 macOS gives no network there, as the counters showed. So the first rule for IPv6
# stops all of it, for others too. The two after it count only if that ever changes.
rules_for() {
    cat <<END

# $1: a sender from another network is forged
block drop in quick on $1 inet from ! ($1:network) to any
# a cell reaches the gateway, the broker and the name server, on its own bridge
pass in quick on $1 inet proto tcp from $CELLS to ($1) port { $GATEWAY, $BROKER, $NAMES } flags S/SA keep state (if-bound)
pass in quick on $1 inet proto udp from $CELLS to ($1) port $NAMES keep state (if-bound)
# and nothing else, and nobody else reaches a network of the cells
block drop in quick on $1 inet from $CELLS to any
block drop in quick on $1 inet from any to $CELLS
# IPv6: finding neighbours is left alone, and a cell gets nothing else
pass in on $1 inet6 proto icmp6 from any to any icmp6-type { 133, 135, 136, 143 } no state tag $NEIGHBOURS
block drop in quick on $1 inet6 from ! ($1:network) to any ! tagged $NEIGHBOURS
block drop in quick on $1 inet6 from $CELLS_V6 to any ! tagged $NEIGHBOURS
block drop in quick on $1 inet6 from any to $CELLS_V6 ! tagged $NEIGHBOURS
END
}

rules() {
    echo "# Written by install.sh of the factory. Change it there, and install again."
    number=$FIRST_BRIDGE
    while [ "$number" -le "$LAST_BRIDGE" ]; do
        rules_for "bridge$number"
        number=$((number + 1))
    done
}

loader() {
    cat <<'END'
#!/bin/sh
# Written by install.sh of the factory. Loads the rule and keeps the filter switched on.
set -eu
PATH="/usr/bin:/bin:/usr/sbin:/sbin"
FOLDER="/etc/factory-cells"
TOKEN_FILE="/var/run/factory-cells.token"

# Loading sets the counters of the rules to zero, so do it only when they are gone.
if ! pfctl -a com.apple/000.factory-cells -s rules 2>/dev/null | grep -qF "block drop in quick"; then
    pfctl -q -a com.apple/000.factory-cells -f "$FOLDER/rules.conf"
fi

# The filter stays on as long as somebody holds a token. Take one if ours is gone.
token=$(cat "$TOKEN_FILE" 2>/dev/null || true)
if [ -z "$token" ] || ! pfctl -s References 2>/dev/null | grep -qwF "$token"; then
    pfctl -E 2>&1 | sed -n 's/^Token : //p' > "$TOKEN_FILE"
    [ -s "$TOKEN_FILE" ]
fi
END
}

service() {
    cat <<END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/sh</string>
        <string>$FOLDER/load.sh</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>StartInterval</key>
    <integer>60</integer>
</dict>
</plist>
END
}

stop() {
    echo "$1" >&2
    exit 1
}

stop_service() {
    [ -f "$SERVICE_FILE" ] || return 0
    launchctl bootout "system/$LABEL" 2>/dev/null || true
    tries=0
    while [ "$tries" -lt 50 ] && launchctl print "system/$LABEL" >/dev/null 2>&1; do
        sleep 0.1
        tries=$((tries + 1))
    done
}

counters() { # each rule that met a packet, and the line with its numbers
    pfctl -a "$ANCHOR" -v -s rules 2>/dev/null |
        awk '/^(pass|block)/ { rule = $0 } /Packets: [1-9]/ { print rule; print }'
}

remove() {
    stop_service
    pfctl -q -a "$ANCHOR" -F rules
    if [ -s "$TOKEN_FILE" ]; then
        # Other programs may hold the filter too. It goes off with the last token.
        pfctl -q -X "$(cat "$TOKEN_FILE")" || true
    fi
    rm -f "$SERVICE_FILE" "$TOKEN_FILE" "$FOLDER/rules.conf" "$FOLDER/load.sh"
    [ ! -d "$FOLDER" ] || rmdir "$FOLDER"
}

undo() {
    trap - EXIT
    echo "That failed. Removing what was installed." >&2
    remove
    exit 1
}

place() { # from standard input to the file $1
    cat > "$1.new"
    chown root:wheel "$1.new"
    chmod 644 "$1.new"
    mv -f "$1.new" "$1"
}

install_all() {
    rules | pfctl -q -n -a "$ANCHOR" -f - ||
        stop "The packet filter does not accept the rule. Nothing was changed."
    pfctl -s rules 2>/dev/null | grep -qF 'anchor "com.apple/*"' ||
        stop "Apple's own rules are not loaded, so ours would not count. Nothing was changed."

    trap undo EXIT
    stop_service
    mkdir -p "$FOLDER"
    chown root:wheel "$FOLDER"
    chmod 755 "$FOLDER"
    rules | place "$FOLDER/rules.conf"
    loader | place "$FOLDER/load.sh"
    service | place "$SERVICE_FILE"
    pfctl -q -a "$ANCHOR" -f "$FOLDER/rules.conf"
    /bin/sh "$FOLDER/load.sh"
    pfctl -a "$ANCHOR" -s rules 2>/dev/null | grep -qF "block drop in quick"
    launchctl bootstrap system "$SERVICE_FILE"
    trap - EXIT
}

need_rights() {
    [ "$(id -u)" = 0 ] || stop "This needs administrator rights. Run it with sudo."
}

case "$*" in
    "--print rules") rules ;;
    "--print loader") loader ;;
    "--print service") service ;;
    "")
        need_rights
        install_all
        echo "Installed. The rule is loaded, and the service keeps it loaded."
        ;;
    "--remove")
        need_rights
        remove
        echo "Removed. The factory starts no cells until the rule is installed again."
        ;;
    "--counters")
        need_rights
        counters
        ;;
    *) stop "Use: install.sh [--remove | --counters | --print rules | --print loader | --print service]" ;;
esac
