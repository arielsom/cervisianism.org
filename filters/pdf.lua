local labels = {}

--- Wrap raw TeX as a Pandoc block.
-- @param text LaTeX source.
-- @return RawBlock.
local function latex(text)
    return pandoc.RawBlock("latex", text)
end

--- Render heading inlines with Pandoc's LaTeX escaping.
-- @param inlines Pandoc inline list.
-- @return LaTeX heading text.
local function latex_title(inlines)
    local doc = pandoc.Pandoc({
        pandoc.Plain(inlines)
    })

    return pandoc.write(doc, "latex"):gsub("%s+$", "")
end

--- Read required publication labels supplied by Python.
-- @param meta Pandoc metadata; missing labels are errors.
function Meta(meta)
    local source = meta["publication-labels"]

    if not source then
        error("Missing publication-labels metadata")
    end

    for _, key in ipairs({
        "demonstration",
        "technique",
        "exercise",
        "continued"
    }) do
        if not source[key] then
            error("Missing publication label: " .. key)
        end

        labels[key] = pandoc.utils.stringify(source[key])
    end
end

--- Replace semantic Divs with TOC or technology box blocks.
-- @param el Pandoc Div.
-- @return Replacement blocks, or nil to preserve the element.
function Div(el)
    if el.classes:includes("table-of-contents") then
        return {
            latex("\\clearpage"),
            latex("\\tableofcontents")
        }
    end

    local label

    if el.classes:includes("demonstration") then
        label = labels.demonstration

    elseif el.classes:includes("included") then
        if el.classes:includes("techniques") then
            label = labels.technique
        elseif el.classes:includes("exercises") then
            label = labels.exercise
        end
    end

    if not label then
        return nil
    end

    local name = ""

    for _, block in ipairs(el.content) do
        if block.t == "Header" then
            name = latex_title(block.content)
            break
        end
    end

    local blocks = pandoc.List()

    blocks:insert(latex(
        "\\begin{technologybox}{" ..
        label .. "}{" .. name .. "}{" ..
        labels.continued .. "}"
    ))

    local previous = nil

    for _, block in ipairs(el.content) do
        if previous == "Para" and block.t == "Para" then
            blocks:insert(latex("\\vspace{6pt}"))
        end

        blocks:insert(block)
        previous = block.t
    end

    blocks:insert(latex("\\end{technologybox}"))

    return blocks
end

--- Center H1 and start H2 on a new page.
-- @param el Pandoc Header.
-- @return Replacement blocks, or nil for other levels.
function Header(el)
    if el.level == 1 then
        local name = latex_title(el.content)

        return latex(
            "\\begin{center}\n" ..
            "{\\LARGE\\bfseries " .. name .. "\\par}\n" ..
            "\\end{center}"
        )
    end

    if el.level == 2 then
        return {
            latex("\\clearpage"),
            el
        }
    end
end

-- Load labels before expanding Divs; transform headings last.
return {
    { Meta = Meta },
    { Div = Div },
    { Header = Header }
}
